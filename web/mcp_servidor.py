"""F6b: servidor MCP (HTTP streamable) en /mcp, con las herramientas de lectura.

Exige un token de acceso OAuth vigente (F6a). Las lecturas devuelven lo mismo que el data.json (ya pasó por la
lista blanca: jamás `serie`); cada una acepta `atleta` y se revisa con `puede_ver`.
"""
import contextlib
import contextvars
import inspect
import json
import logging
from datetime import date, timezone

from dashboard import basculas
from dashboard.ajustes import ConfigError, normalizar_config
import anyio
from sqlalchemy import select
from starlette.concurrency import run_in_threadpool

from dashboard.metricas import semana as mt_semana

from .atleta import crudo_de, plan_guardado
from . import avisos, calculo, cambios, cuerpo_forma, hora, oauth, plan_vivo
from .modelos import Cambio, Coach, Usuario
from .permisos import puede_editar, puede_ver
from .plan_web import _fecha

log = logging.getLogger("web.mcp")

REGLAS = ("Reglas fijas: haz cambios conservadores (poco a poco, nunca saltos grandes); si la persona reporta dolor, "
          "dile que pare y descanse; esto no es consejo médico.")
_ACTOR: contextvars.ContextVar = contextvars.ContextVar("mcp_actor", default=None)


from mcp.server.mcpserver.exceptions import ToolError


class Rechazo(ToolError):
    """Mensaje en español que la IA le puede repetir a la persona (el SDK solo muestra el texto de ToolError)."""


def resolver(db, actor: Usuario, atleta: int | None) -> Usuario:
    """Por defecto, el propio actor; otra persona solo si puede_ver (404 equivalente: mismo mensaje exista o no)."""
    if atleta is None or atleta == actor.id:
        return actor
    if not puede_ver(db, actor, atleta):
        raise Rechazo("No tienes acceso a esa persona.")
    a = db.get(Usuario, atleta)
    if a is None or a.borrado is not None:
        raise Rechazo("No tienes acceso a esa persona.")
    return a


def _data(db, actor: Usuario, atleta: int | None, ahora_utc) -> tuple[Usuario, dict]:
    a = resolver(db, actor, atleta)
    try:
        return a, calculo.calcular(db, a, ahora_utc=ahora_utc, pref="" if a.id == actor.id else f"/a/{a.id}")
    except calculo.SinConfig:
        raise Rechazo("Esa persona aún no tiene ajustes ni plan.")
    except Exception as e:
        log.warning("mcp: preparar la información del atleta (%s)", type(e).__name__)
        raise Rechazo("No se pudo preparar la información.")


def _con_plan(a: Usuario) -> None:
    if a.sin_plan:
        raise Rechazo("Esa persona no tiene plan de running (solo ve cómo va). Usa resumen_hoy, corridas_recientes o progreso; "
                      "para tener plan, ella misma debe pedirlo en Ajustes.")


def _trozo(d: dict, *claves) -> dict:
    return {k: d[k] for k in claves if k in d}


def resumen_hoy(db, actor, atleta, ahora) -> dict:
    _, d = _data(db, actor, atleta, ahora)
    return {**_trozo(d, "generado", "datos_al", "hoy", "ultima_corrida", "rhr_promedio_7d", "aviso_zonas", "carreras")}


def semana(db, actor, atleta, ahora) -> dict:
    _con_plan(resolver(db, actor, atleta))
    _, d = _data(db, actor, atleta, ahora)
    return _trozo(d, "semana", "semana_hoy_idx")


def plan(db, actor, atleta, ahora) -> dict:
    _con_plan(resolver(db, actor, atleta))
    _, d = _data(db, actor, atleta, ahora)
    return _trozo(d, "plan", "semanas_hoy", "semana_hoy_idx", "carreras", "mejores_marcas")


def corridas_recientes(db, actor, atleta, ahora) -> dict:
    _, d = _data(db, actor, atleta, ahora)
    p = d.get("progreso") or {}
    return {"ultima_corrida": d.get("ultima_corrida"), "corridas": (p.get("corridas") or [])[-10:],
            "mejores_marcas": d.get("mejores_marcas")}


def progreso(db, actor, atleta, ahora) -> dict:
    _, d = _data(db, actor, atleta, ahora)
    return {"progreso": d.get("progreso"), "composicion": d.get("composicion"), "detalles": d.get("detalles")}


def ver_ajustes(db, actor, atleta, ahora) -> dict:
    a = resolver(db, actor, atleta)
    crudo = crudo_de(db, a)
    if crudo is None:
        raise Rechazo("Esa persona aún no tiene ajustes.")
    return {"ajustes": crudo}


def historial(db, actor, atleta, ahora) -> dict:
    a = resolver(db, actor, atleta)
    crudo = crudo_de(db, a)
    hoy = _hoy(ahora, crudo)
    snaps = cambios.instantanea(db, a.id, cambios.CAMPOS)
    return {"cambios": [{"id": c.id, "fecha": c.fecha.isoformat(timespec="minutes"), "quien": cambios.autor_texto(db, c),
                         "via": c.via, "descripcion": c.descripcion, "nota": c.nota,
                         "se_puede_deshacer": cambios.puede_deshacer(c, crudo, hoy, snaps)}
                        for c in cambios.historial(db, a.id, 30)]}


def mis_atletas(db, actor, atleta, ahora) -> dict:
    filas = db.execute(select(Usuario).join(Coach, Coach.atleta_id == Usuario.id)
                       .where(Coach.coach_id == actor.id, Usuario.borrado.is_(None)).order_by(Coach.creado)).scalars()
    return {"yo": {"id": actor.id, "nombre": cambios.nombre_de(db, actor.id)},
            "atletas": [{"id": u.id, "nombre": cambios.nombre_de(db, u.id)} for u in filas]}


# (nombre, función, descripción)
LECTURAS = [
    ("resumen_hoy", resumen_hoy, "Resumen de hoy: semáforo de recuperación, qué toca hoy y la última corrida."),
    ("semana", semana, "La semana en curso: sesiones del plan contra lo hecho, minutos y kilómetros."),
    ("plan", plan, "El plan completo por semanas, carreras y mejores marcas."),
    ("corridas_recientes", corridas_recientes, "Las últimas corridas con FC promedio, tiempo sobre el techo y plan contra real."),
    ("progreso", progreso, "Progreso de la base aeróbica y composición corporal (InBody)."),
    ("ver_ajustes", ver_ajustes, "Los ajustes actuales (nivel, actividades, días, carreras, eventos)."),
    ("historial", historial, "Los últimos cambios hechos al plan y a los ajustes, y quién los hizo."),
    ("mis_atletas", mis_atletas, "Las personas que entrenas como coach (la tuya siempre va incluida). Úsalo para obtener el `atleta` de las otras herramientas."),
]


# ---------- escrituras (F6c): mismas funciones que los botones, vía "ia" ----------

def _editable(db, actor, atleta) -> tuple[Usuario, dict, dict | None, date]:
    a = resolver(db, actor, atleta)
    if not puede_editar(db, actor, a.id):
        raise Rechazo("Solo puedes ver a esa persona, no cambiarle el plan.")
    _con_plan(a)
    crudo = crudo_de(db, a)
    if crudo is None:
        raise Rechazo("Esa persona aún no tiene ajustes ni plan.")
    return a, crudo, plan_guardado(db, a), None

RESUMEN = ("Siempre manda `resumen`: una descripción detallada para la persona, en lenguaje normal y en segunda persona. "
           "Incluye qué cambiaste (semana, día y sesión, con los valores de antes y de después), por qué lo cambiaste "
           "(lo que te dijo o lo que viste en sus datos) y qué notará en su plan. Sin ids internos. Escribe todo lo que "
           "haga falta; la web lo muestra colapsado si es largo. No basta con decir qué sesión cambiaste: di qué cambió dentro "
           "de ella. Por ejemplo: «Aumenté 1 minuto de Zona 1 al final del calentamiento», «Subí el volumen de la semana "
           "10% (de 120 a 132 min)», «Cambié el trote continuo por intervalos 4× (3' Z2 + 1' caminata)».")


def _guardar(db, actor, a, desc, paquete, resumen=None) -> dict:
    try:
        c = cambios.aplicar_cambio(db, a, actor, "ia", desc, paquete, nota=resumen)
    except cambios.SinPermiso:
        raise Rechazo("No tienes permiso para cambiar a esa persona.")
    return {"hecho": desc, "cambio_id": c.id,
            "para_deshacer": f"Llama a la herramienta `deshacer` con cambio_id={c.id}" +
                             ("" if cambios.puede_deshacer(c, snaps=cambios.instantanea(db, a.id, cambios.CAMPOS)) else " (este cambio no se puede deshacer: avísale a la persona)")}


def _hoy(ahora, crudo) -> date:
    return hora.hoy_de(ahora, crudo)


def agregar_carrera(db, actor, ahora, atleta, *, fecha: str, nombre: str = "Carrera", distancia_km: float | None = None, resumen: str | None = None) -> dict:
    """Agrega una carrera de paso (fecha AAAA-MM-DD, hoy o después; `distancia_km` opcional): la persona sigue con su plan y esa semana la
    carrera es su sesión larga. No cambia ni rehace el plan. No sirve para «quiero entrenar para esta carrera»: eso es un plan nuevo y lo
    arma la persona en la web (Plan › Agregar carrera)."""
    a, crudo, _, _ = _editable(db, actor, atleta)
    try:
        f = _fecha(fecha, "fecha de la carrera")
        if f < _hoy(ahora, crudo).isoformat():
            raise ConfigError("fecha de la carrera: debe ser hoy o después")
        nuevo = plan_vivo.agregar_carrera(crudo, f, distancia_km or None, nombre.strip() or "Carrera")
    except (ConfigError, ValueError) as ex:
        raise Rechazo(str(ex)) from None
    return _guardar(db, actor, a, f"Agregó la carrera de paso «{nombre.strip() or 'Carrera'}» el {f} (IA)", {"ajustes": nuevo}, resumen)


def agregar_evento(db, actor, ahora, atleta, *, tipo: str, desde: str, hasta: str | None = None, modo: str | None = None, resumen: str | None = None) -> dict:
    """Agrega un evento al plan: tipo `viaje`, `enfermedad` o `lesion`. Para viaje, `modo`: `pausa` (sin correr, el plan espera),
    `menos` (semana ligera) o `igual` (sigue entrenando igual; es lo que se usa si la persona dice que va a seguir entrenando).
    Enfermedad y lesión siempre pausan el plan; sin `hasta` queda abierto hasta que la persona esté bien."""
    a, crudo, plan, _ = _editable(db, actor, atleta)
    if tipo not in ("viaje", "enfermedad", "lesion"):
        raise Rechazo("tipo: elige viaje, enfermedad o lesion.")
    try:
        d = _fecha(desde, "desde")
        h = _fecha(hasta, "hasta") if hasta else None
        if tipo == "viaje":
            if not h:
                raise ConfigError("Un viaje necesita fecha de regreso (`hasta`).")
            modo = modo or "igual"
            if modo not in ("pausa", "menos", "igual"):
                raise ConfigError("modo: pausa, menos o igual.")
        else:
            modo = None
        nuevo = plan_vivo.agregar_evento(crudo, tipo, d, h, modo=modo)
    except (ConfigError, ValueError) as ex:
        raise Rechazo(str(ex)) from None
    return _guardar(db, actor, a, f"Agregó {tipo} desde {d}" + (f" hasta {h}" if h else "") + (f" (modo {modo})" if modo else "") + " (IA)",
                    {"ajustes": nuevo}, resumen)


def editar_sesion(db, actor, ahora, atleta, *, semana: int, sesion_id: str, filas: list[dict], veces: dict[str, int] | None = None, resumen: str | None = None) -> dict:
    """Reemplaza los pasos de una sesión Z2, larga o variada. Cada fila: {tipo: trote|caminata, min, zona: Z1..Z5, grupo: 0-4,
    nota, opcional}. Las filas con el mismo `grupo` (1-4) se repiten `veces[grupo]` veces."""
    a, crudo, plan, _ = _editable(db, actor, atleta)
    try:
        if not plan:
            raise ConfigError("Esa persona aún no tiene plan.")
        nuevo = plan_vivo.editar_sesion(plan, semana, sesion_id,
                                        plan_vivo.pasos_de_filas(filas, {int(k): int(x) for k, x in (veces or {}).items()}))
    except (ConfigError, ValueError, KeyError, TypeError) as ex:
        raise Rechazo(str(ex) if not isinstance(ex, KeyError) else "Faltan datos.") from None
    ses = next((x for w in plan.get("weeks") or [] if w.get("n") == semana for x in w.get("sessions") or [] if x.get("id") == sesion_id), None)
    return _guardar(db, actor, a, f"Cambió la sesión {(ses or {}).get('name') or 'de entreno'} de la semana {semana} (IA)", {"plan": nuevo}, resumen)


def repetir_semana(db, actor, ahora, atleta, *, semana: int | None = None, resumen: str | None = None) -> dict:
    """Repetir semanas. Sin `semana`: la semana en curso se repite la próxima semana (el plan se recorre una). Con `semana` (de la 1 a la
    actual; la pasada es la actual − 1): desde esta semana se vuelve a hacer esa y el resto se recorre. Con carrera objetivo se quitan semanas de carga para que la carrera siga en su fecha."""
    a, crudo, plan, _ = _editable(db, actor, atleta)
    try:
        hoy = _hoy(ahora, crudo)
        cfg = plan_vivo.con_pausas(normalizar_config(crudo), hoy)
        n = mt_semana.semana_del_plan(hoy, cfg)
        if n is None:
            raise ConfigError("Hoy no hay una semana de plan para repetir.")
        if semana is None:
            nuevo, info = plan_vivo.repetir(crudo, plan or {"weeks": []}, cfg, hoy)
        else:
            nuevo, info = plan_vivo.retomar(crudo, plan or {"weeks": []}, cfg, hoy, semana)
    except (ConfigError, ValueError) as ex:
        raise Rechazo(str(ex)) from None
    quita = f"; se quitaron las semanas {', '.join(map(str, info['quita']))}" if info["quita"] else ""
    desc = f"Repitió desde la semana {n}" if semana is None else f"Repitió desde la semana {semana}"
    return _guardar(db, actor, a, f"{desc}{quita} (IA)", {"ajustes": nuevo}, resumen)


def registrar_inbody(db, actor, ahora, atleta, *, fecha: str, peso_kg: float, mme_kg: float | None = None,
                     pgc: float | None = None, grasa_kg: float | None = None, bascula: str | None = None,
                     resumen: str | None = None) -> dict:
    """Agrega o reemplaza la medición InBody de un día (peso, masa muscular esquelética, % de grasa). `bascula` es obligatoria:
    el modelo que dice la hoja, en texto libre (por ejemplo «InBody 270»); si no lo sabes, pregúntaselo a la persona."""
    a, crudo, plan, _ = _editable(db, actor, atleta)
    etiqueta = basculas.etiqueta(basculas.limpiar_bascula(bascula))
    if not etiqueta:
        raise Rechazo("Falta la báscula: manda en `bascula` el modelo que dice la hoja (por ejemplo «InBody 270»). No se guardó nada.")
    meds = cambios.instantanea(db, a.id, ("inbody",))["inbody"]
    previa = next((x for x in meds if x["fecha"] == fecha), None)
    # el formulario borra lo que no viene: se parte de lo que ya tenía esa fecha y se pisa solo lo que manda la IA
    form = {k: str(v) for k, v in cuerpo_forma.valores_form(previa or {}).items()}
    nuevos = {"fecha": fecha, "peso_kg": peso_kg, "mme_kg": mme_kg, "pgc": pgc, "masa_grasa_kg": grasa_kg, "bascula": etiqueta}
    form.update({k: str(v) for k, v in nuevos.items() if v is not None})
    if not form.get("mme_kg") or not form.get("pgc"):
        raise Rechazo("Una medición InBody necesita peso, masa muscular esquelética y % de grasa.")
    try:
        med = cuerpo_forma.medicion_desde_form(form, previa, exige_bascula=True)
    except (ConfigError, ValueError) as ex:
        raise Rechazo(str(ex)) from None
    nuevas = sorted([x for x in meds if x["fecha"] != med["fecha"]] + [med], key=lambda x: x["fecha"])
    return _guardar(db, actor, a, f"{'Editó' if previa else 'Agregó'} la medición InBody del {med['fecha']} (IA)", {"inbody": nuevas}, resumen)


def deshacer(db, actor, ahora, atleta, *, cambio_id: int, resumen: str | None = None) -> dict:
    """Deshace un cambio (el `cambio_id` viene en la respuesta de cada escritura o en `historial`)."""
    try:
        c = db.get(Cambio, cambio_id)
        hoy = _hoy(ahora, crudo_de(db, db.get(Usuario, c.atleta_id))) if c is not None else None
        nuevo = cambios.deshacer(db, actor, cambio_id, via="ia", hoy=hoy, nota=resumen)
    except cambios.SinPermiso:
        raise Rechazo("No encontré ese cambio o no tienes permiso.") from None
    except cambios.NoSeDeshace as ex:
        raise Rechazo(str(ex)) from None
    return {"hecho": "Deshizo el cambio.", "cambio_id": nuevo.id}


ESCRITURAS = [("agregar_carrera", agregar_carrera), ("agregar_evento", agregar_evento),
              ("editar_sesion", editar_sesion), ("repetir_semana", repetir_semana),
              ("registrar_inbody", registrar_inbody), ("deshacer", deshacer)]



def construir(app):
    """El MCPServer con las herramientas y la app ASGI con la verificación del token."""
    from mcp.server.mcpserver import MCPServer

    srv = MCPServer("Ahí la Llevas", instructions="Entrenamiento de la persona que te conectó. " + REGLAS)

    def registrar(nombre, fn, desc):
        def herramienta(atleta: int | None = None) -> str:
            actor_id = _ACTOR.get()
            with app.state.sesiones() as db:
                actor = db.get(Usuario, actor_id) if actor_id else None
                if actor is None:
                    raise Rechazo("Sin sesión.")
                ahora = app.state.reloj().astimezone(timezone.utc).replace(tzinfo=None)
                return json.dumps(fn(db, actor, atleta, ahora), ensure_ascii=False, default=str)
        herramienta.__name__ = nombre
        srv.add_tool(herramienta, name=nombre, description=f"{desc} `atleta` (opcional): id de otra persona a la que entrenas. {REGLAS}")

    def registrar_escritura(nombre, fn):
        params = list(inspect.signature(fn).parameters.values())[4:]   # tras db, actor, ahora, atleta
        firma = inspect.Signature([inspect.Parameter("atleta", inspect.Parameter.KEYWORD_ONLY, default=None, annotation=int | None),
                                   *params])

        def herramienta(**kw):
            actor_id = _ACTOR.get()
            with app.state.sesiones() as db:
                actor = db.get(Usuario, actor_id) if actor_id else None
                if actor is None:
                    raise Rechazo("Sin sesión.")
                ahora = app.state.reloj().astimezone(timezone.utc).replace(tzinfo=None)
                try:
                    return json.dumps(fn(db, actor, ahora, kw.pop("atleta", None), **kw), ensure_ascii=False, default=str)
                finally:
                    avisos.enviar_pendientes(db, app.state.settings, app.state.mandar_push)   # corre en un hilo: no bloquea el event loop
        herramienta.__signature__ = firma
        herramienta.__annotations__ = {p.name: p.annotation for p in firma.parameters.values()}
        herramienta.__name__ = nombre
        doc = " ".join((fn.__doc__ or "").split())
        srv.add_tool(herramienta, name=nombre, description=f"{doc} Devuelve qué cambió y cómo deshacerlo. `atleta` (opcional): "
                     f"id de otra persona a la que entrenas. {RESUMEN} {REGLAS}")

    for n, f, d in LECTURAS:
        registrar(n, f, d)
    for n, f in ESCRITURAS:
        registrar_escritura(n, f)
    return srv


MCP_REQUEST_LIMIT_SECONDS = 30


def close_when_done(inner, limit_seconds: float):
    """ASGI wrapper: return as soon as the last body chunk is sent, and never keep a request open past `limit_seconds`.

    In production some POST /mcp from Claude stayed open until Cloud Run's 300 s timeout after answering, and Cloud Run
    bills every second a request is open (Dec 2026: ~90% of the instance time). Our tools answer in well under a second.
    """
    async def wrapped(scope, receive, send):
        state = {"started": False, "finished": False}

        async def tracking_send(message):
            if message["type"] == "http.response.start":
                state["started"] = True
            elif message["type"] == "http.response.body" and not message.get("more_body", False):
                state["finished"] = True
            await send(message)
            if state["finished"]:
                scope_cancel.cancel()

        with anyio.move_on_after(limit_seconds) as scope_cancel:
            await inner(scope, receive, tracking_send)
        if state["finished"]:
            return
        if not state["started"]:
            await send({"type": "http.response.start", "status": 504, "headers": [(b"content-length", b"0")]})
        await send({"type": "http.response.body", "body": b"", "more_body": False})

    return wrapped


def montar_mcp(app, settings) -> None:
    """Monta el servidor MCP como sub-app ASGI en `/mcp` (con su lifespan): no encaja en un `APIRouter`."""
    base = settings.base_url.rstrip("/")
    srv = construir(app)
    from urllib.parse import urlsplit

    from mcp.server.transport_security import TransportSecuritySettings
    host = urlsplit(base).netloc
    seguridad = TransportSecuritySettings(enable_dns_rebinding_protection=True, allowed_hosts=[host, "localhost:*", "127.0.0.1:*"],
                                          allowed_origins=[base, "https://claude.ai", "https://chatgpt.com"])
    interna = close_when_done(
        srv.streamable_http_app(streamable_http_path="/", stateless_http=True, json_response=True, transport_security=seguridad),
        MCP_REQUEST_LIMIT_SECONDS)
    reto = f'Bearer resource_metadata="{base}/.well-known/oauth-protected-resource"'

    def quien(token) -> int | None:
        with app.state.sesiones() as db:
            u = oauth.usuario_de_token(db, token, app.state.reloj().astimezone(timezone.utc).replace(tzinfo=None))
            return u.id if u else None

    async def con_token(scope, receive, send):
        if scope["type"] != "http":
            return await interna(scope, receive, send)
        cab = {k.decode().lower(): v.decode("latin-1") for k, v in scope["headers"]}
        partes = cab.get("authorization", "").split(" ", 1)
        token = partes[1].strip() if len(partes) == 2 and partes[0].lower() == "bearer" else None
        uid = await run_in_threadpool(quien, token)
        if uid is None:
            cuerpo = b'{"error":"invalid_token"}'
            await send({"type": "http.response.start", "status": 401, "headers": [
                (b"www-authenticate", reto.encode()), (b"content-type", b"application/json"),
                (b"content-length", str(len(cuerpo)).encode()), (b"cache-control", b"no-store")]})
            return await send({"type": "http.response.body", "body": cuerpo})
        tok = _ACTOR.set(uid)
        try:
            await interna(scope, receive, send)
        finally:
            _ACTOR.reset(tok)

    previo = app.router.lifespan_context

    @contextlib.asynccontextmanager
    async def vida(a):
        async with previo(a), srv.session_manager.run():
            yield

    app.router.lifespan_context = vida
    app.mount("/mcp", con_token)

    class _Exacta:   # Claude y ChatGPT llaman a BASE_URL/mcp sin diagonal; el Mount solo atiende /mcp/…
        async def __call__(self, scope, receive, send):
            raiz = scope.get("root_path", "")
            await con_token(dict(scope, path=raiz + "/mcp/", raw_path=(raiz + "/mcp/").encode(), root_path=raiz + "/mcp"),
                            receive, send)

    from starlette.routing import Route
    app.router.routes.insert(0, Route("/mcp", _Exacta()))
