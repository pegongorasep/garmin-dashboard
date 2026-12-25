"""N2 y N3: avisos push de Juntos (reacciones y comentarios) y de cambios hechos por otra persona o por la IA. Lógica sin rutas.

Todo corre DESPUÉS de que la acción principal ya se guardó (commit) y nunca lanza: si algo falla, la acción no cambia.
Los nombres son los mismos que ya se ven en Juntos (`grupos.nombre_de`, solo si quien recibe ve a esa persona). Nunca sale el texto
del comentario ni el nombre de la actividad. Cada aviso va en el idioma de la cuenta de quien lo recibe.
"""
import hashlib
import logging
from datetime import date, timedelta, timezone

from sqlalchemy import delete, or_, select

from dashboard import i18n

from .atleta import crudo_de
from .db import deshacer
from . import grupos, hora, menciones, permisos, premios, push
from .moderation.hidden import blocked_with
from .modelos import Cambio, ChatLeido, ChatMensaje, ChatReaccion, Comentario, Grupo, MiembroGrupo, NotificacionEnviada, Usuario, ahora

log = logging.getLogger("web.avisos")

URL_JUNTOS = "/#juntos"
CHAT_PRESENTE_S = 30                    # quien tuvo el chat abierto hace menos que esto no recibe la push
CHAT_TEXTO = 80                         # caracteres del mensaje que caben en la notificación
ESPERA_COACH = timedelta(minutes=10)    # máximo un aviso de cambios por atleta en este lapso
CLAVE_COACH = "coach:"
PENDIENTES = "avisar_cambios"           # llave de `db.info`: ids de cambios que esperan su aviso


def _texto_foto(idioma: str, texto: str | None) -> str:
    """«📷 texto», o «📷 Foto» sin texto: lo que dice el aviso de un mensaje con foto."""
    return f"📷 {texto}" if texto else i18n.t("chat.foto", idioma)


def _nombre(db, recibe: Usuario, autor: Usuario, idioma: str) -> str:
    """El nombre del autor tal como lo vería quien recibe en Juntos; si no lo ve, «Alguien»."""
    return grupos.nombre_de(autor) if permisos.puede_ver_social(db, recibe, autor.id) else i18n.t("notif.alguien", idioma)


def reaccion(db, settings, reactor: Usuario, dueno_id: int, clave: str, mandar=None) -> int:
    """Una reacción NUEVA avisa al dueño de la actividad (no a uno mismo). Una sola vez por reactor y actividad."""
    try:
        if dueno_id == reactor.id:
            return 0
        dueno = db.get(Usuario, dueno_id)
        if dueno is None or reactor.id in blocked_with(db, dueno_id):   # a blocked person's reaction never reaches the blocker
            return 0
        texto = lambda idioma: (i18n.t("notif.prueba_t", idioma), i18n.t("notif.reaccion_x", idioma, nombre=_nombre(db, dueno, reactor, idioma)))   # noqa: E731
        return push.notificar(db, settings, dueno, "social", texto, URL_JUNTOS, f"reac:{clave}"[:60], clave=f"reac:{reactor.id}:{clave}", mandar=mandar)
    except Exception as e:   # noqa: BLE001
        log.warning("avisos: reacción (%s)", type(e).__name__)
        return 0


def comentario(db, settings, autor: Usuario, dueno_id: int, clave: str, mandar=None) -> int:
    """Un comentario nuevo avisa al dueño y a quienes ya comentaron ahí, menos al autor, y solo a quien todavía puede ver esa actividad.
    Un solo lote de envío para todos (3 s en total)."""
    from . import feed   # aquí adentro: feed -> calculo -> cambios -> avisos
    try:
        ids = {dueno_id, *db.scalars(select(Comentario.autor_id).where(Comentario.clave == clave, Comentario.dueno_id == dueno_id))}
        ids.discard(autor.id)
        avisos = []
        for uid in sorted(ids):
            u = db.get(Usuario, uid)
            if u is None or u.borrado is not None or not any(d.id == dueno_id for d in feed.duenos_visibles(db, u)) or autor.id in blocked_with(db, uid):
                continue
            k = "notif.comentario_x" if uid == dueno_id else "notif.comentario_tambien_x"
            texto = lambda idioma, u=u, k=k: (i18n.t("notif.prueba_t", idioma), i18n.t(k, idioma, nombre=_nombre(db, u, autor, idioma)))   # noqa: E731
            avisos.append(push.Aviso(u, "social", texto, URL_JUNTOS, f"com:{clave}"[:60]))
        return push.notificar_varios(db, settings, avisos, mandar) if avisos else 0
    except Exception as e:   # noqa: BLE001
        log.warning("avisos: comentario (%s)", type(e).__name__)
        return 0


def chat_mensaje(db, settings, autor: Usuario, grupo_id: int, texto: str, *, con_foto: bool = False, mandar=None, mensaje_id: int | None = None,
                 mencionados: list[int] | None = None) -> int:
    """Un mensaje de persona del chat avisa a los demás miembros del grupo (pausados incluidos: siguen leyendo), menos a quien lo
    silenció, a quien tuvo el chat abierto hace < 30 s y a quien tiene apagado el tipo «chat». Un solo lote de envío (3 s en total).
    Cada mensaje manda su push (clave `chat:<grupo>:<mensaje>`: solo evita repetir el mismo); salen urgentes (`Urgency: high`).
    `tag` `chat-<id>`: el teléfono muestra una sola notificación por grupo (el sw la renueva con cada mensaje).
    A los `mencionados` (ids con ficha ya validada) les llega, en lugar del aviso de chat, uno tipo «mencion» que atraviesa el silencio
    del chat (no el chat abierto; con «mencion» apagado reciben el aviso normal de chat si no lo silenciaron); `tag` `mencion-<grupo>-<mensaje>`. Los nombres salen sin fichas."""
    try:
        g = db.get(Grupo, grupo_id)
        if g is None:
            return 0
        presente = ahora() - timedelta(seconds=CHAT_PRESENTE_S)
        marca = mensaje_id if mensaje_id is not None else ahora().strftime("%Y%m%d%H%M%S%f")
        noms = menciones.nombres(db, grupo_id, menciones.ids_de(texto))
        quieren = set(mencionados or ())
        cortos: dict[str, str] = {}

        def corto_en(idioma: str) -> str:
            if idioma not in cortos:
                c = " ".join((menciones.armar(texto, noms, idioma)[0] or "").split())
                cortos[idioma] = c if len(c) <= CHAT_TEXTO else c[:CHAT_TEXTO - 1].rstrip() + "…"
            return cortos[idioma]
        filas = db.execute(
            select(Usuario, ChatLeido.visto).select_from(MiembroGrupo).join(Usuario, Usuario.id == MiembroGrupo.usuario_id)
            .outerjoin(ChatLeido, (ChatLeido.grupo_id == MiembroGrupo.grupo_id) & (ChatLeido.usuario_id == MiembroGrupo.usuario_id))
            .where(MiembroGrupo.grupo_id == grupo_id, MiembroGrupo.usuario_id != autor.id).order_by(Usuario.id)).all()
        silenciados = set(db.scalars(select(MiembroGrupo.usuario_id).where(
            MiembroGrupo.grupo_id == grupo_id, MiembroGrupo.chat_silenciado.is_(True))))
        avisos = []
        bloqueados = blocked_with(db, autor.id)   # nobody blocked in either direction gets a push about this message
        for u, visto in filas:
            if u.borrado is not None or u.id in bloqueados or (visto is not None and visto >= presente):
                continue
            quien = _de_pila(autor, push.idioma_de(u))
            if u.id in quieren and push._quiere(db, u, "mencion"):   # «Menciones» apagado: cae al aviso normal del chat
                t = lambda idioma, quien=quien: (i18n.t("notif.prueba_t", idioma), i18n.t("notif.mencion_x", idioma, nombre=quien, grupo=g.nombre, texto=(_texto_foto(idioma, corto_en(idioma)) if con_foto else corto_en(idioma))))   # noqa: E731
                avisos.append(push.Aviso(u, "mencion", t, _url_grupo(u, grupo_id, "/chat"), f"mencion-{grupo_id}-{marca}", f"mencion:{grupo_id}:{marca}", urgente=True))
                continue
            if u.id in silenciados:
                continue
            t = lambda idioma, quien=quien: (i18n.t("notif.prueba_t", idioma), i18n.t("notif.chat_x", idioma, nombre=quien, grupo=g.nombre, texto=(_texto_foto(idioma, corto_en(idioma)) if con_foto else corto_en(idioma))))   # noqa: E731
            avisos.append(push.Aviso(u, "chat", t, _url_grupo(u, grupo_id, "/chat"), f"chat-{grupo_id}", f"chat:{grupo_id}:{marca}", urgente=True))
        return push.notificar_varios(db, settings, avisos, mandar) if avisos else 0
    except Exception as e:   # noqa: BLE001
        log.warning("avisos: chat (%s)", type(e).__name__)
        deshacer(db, "")
        return 0


def invitacion_grupo(db, settings, invitado: Usuario, quien: Usuario, grupo: Grupo, invitacion_id: int, mandar=None) -> int:
    """Push to someone invited to a group by search: «{nombre} te invita a {grupo}». Type `invitacion_grupo` (own toggle in /notificaciones);
    tapping opens the Grupos tab where the invitation card waits. Once per invitation (clave). Never raises."""
    try:
        if invitado.id in blocked_with(db, quien.id):
            return 0
        t = lambda idioma: (i18n.t("notif.prueba_t", idioma), i18n.t("notif.invitacion_x", idioma, nombre=_de_pila(quien, idioma), grupo=grupo.nombre))   # noqa: E731
        return push.notificar(db, settings, invitado, "invitacion_grupo", t, "/#viaje", f"invitacion-{invitacion_id}", f"invitacion:{invitacion_id}", mandar)
    except Exception as e:   # noqa: BLE001
        log.warning("avisos: invitación (%s)", type(e).__name__)
        deshacer(db, "")
        return 0


# --- cambios del coach o de la IA ---

def anotar_cambio(db, c: Cambio) -> None:
    """Lo llama `aplicar_cambio` tras su commit: anota que ese cambio merece aviso (otra persona lo hizo, o fue la IA).
    No hace red; quien cierra la sesión (`enviar_pendientes`) lo manda."""
    if c.autor_id is not None and c.via in ("web", "coach", "ia") and (c.autor_id != c.atleta_id or c.via == "ia"):
        db.info.setdefault(PENDIENTES, []).append(c.id)


def enviar_pendientes(db, settings, mandar=None) -> None:
    """Manda los avisos anotados en esta sesión. Nunca lanza. Máximo uno por atleta cada 10 minutos."""
    ids = db.info.pop(PENDIENTES, None)
    if not ids:
        return
    for cid in ids:
        try:
            _cambio(db, settings, cid, mandar)
        except Exception as e:   # noqa: BLE001
            deshacer(db, "avisos: cambio", e, log)


def _cambio(db, settings, cambio_id: int, mandar) -> None:
    c = db.get(Cambio, cambio_id)
    if c is None or c.autor_id is None:
        return
    atleta, autor = db.get(Usuario, c.atleta_id), db.get(Usuario, c.autor_id)
    if atleta is None or autor is None:
        return
    reciente = db.scalar(select(NotificacionEnviada.id).where(
        NotificacionEnviada.usuario_id == atleta.id, NotificacionEnviada.clave.like(CLAVE_COACH + "%"),
        NotificacionEnviada.fecha > ahora() - ESPERA_COACH).limit(1))
    if reciente is not None:
        return
    from . import cambios
    nombre = cambios.nombre_de(db, autor.id)
    if c.via == "ia":
        k = "notif.coach_x_ia" if autor.id == atleta.id else "notif.coach_x_ia_de"
    else:
        k = "notif.coach_x_coach"
    texto = lambda idioma: (i18n.t("notif.coach_t", idioma), i18n.t(k, idioma, nombre=nombre))   # noqa: E731
    push.notificar(db, settings, atleta, "coach", texto, f"/historial#c{c.id}", "coach", clave=f"{CLAVE_COACH}{c.id}", mandar=mandar)


# --- N3: ya llegó tu corrida ---

RUN_TYPES = ("running", "treadmill_running", "trail_running", "track_running")   # los de `defaults.yaml`
URL_HOY = "/"


def corridas_nuevas(db, u: Usuario, actividades: list, previas: set, hoy) -> list:
    """Las corridas del paquete que no estaban en la base y cuya fecha local es hoy o ayer (en la zona de la persona)."""
    dias = {hoy.isoformat(), (hoy - timedelta(days=1)).isoformat()}
    vistas, nuevas = set(), []
    for a in actividades or []:
        i = str(a.get("id"))
        if i in previas or i in vistas or (a.get("activityType") or {}).get("typeKey") not in RUN_TYPES:
            continue
        vistas.add(i)
        if str(a.get("startTimeLocal") or "")[:10] in dias:
            nuevas.append(a)
    return nuevas


def cumple_sesion(data: dict, actividad: dict) -> bool:
    """¿Esa corrida completa con certeza una sesión del plan? Solo lee el `data.json` ya calculado (sin ids): en su día tiene que
    haber exactamente una corrida con esos minutos (el motor asigna las sesiones por fecha y minutos), con esos km, y con una
    sesión «hecha»; y ninguna otra corrida de esa semana sin sesión (pudo quitársela). Ante cualquier duda, no."""
    dia = str(actividad.get("startTimeLocal") or "")[:10]
    minutos = round(actividad["duration"] / 60)
    km = (actividad.get("distance") or 0) / 1000
    km = round(km, 2) if km >= 0.05 else None   # como `actividades_del_dia`
    semana = next((s for s in data.get("semanas_hoy") or [] if any(d.get("fecha") == dia for d in s.get("dias") or [])), None)
    if semana is None:
        return False
    corridas = [(d.get("fecha"), x) for d in semana.get("dias") or [] for x in d.get("actividades") or [] if x.get("cat") == "run"]
    iguales = [x for f, x in corridas if f == dia and x.get("minutos") == minutos]
    if len(iguales) != 1 or iguales[0].get("km") != km or (iguales[0].get("sesion") or {}).get("estado") != "hecha":
        return False
    # Con la semana llena, una corrida nueva puede quedarse la sesión de otra (que pasa a extra): no cumplió nada nuevo.
    return all(x.get("sesion") for _, x in corridas if x is not iguales[0])


def _sesion_cumplida(db, settings, u: Usuario, actividad: dict, ahora_utc) -> bool:
    """`cumple_sesion` con el data.json recién calculado. Un fallo del cálculo deja el aviso simple."""
    from . import calculo   # aquí adentro: calculo -> cambios -> avisos
    try:
        if not settings.cookie_segura or not push.puede_recibir(db, u, "corrida", settings):   # nadie lo recibiría: no se calcula
            return False
        return cumple_sesion(calculo.calcular_base(db, u, ahora_utc), actividad)
    except Exception as e:   # noqa: BLE001
        deshacer(db, "avisos: sesión de la corrida", e, log)
        return False


def corrida(db, settings, u: Usuario, nuevas: list, mandar=None, ahora_utc=None) -> int:
    """Un solo aviso por subida con las corridas nuevas («Ya llegó tu corrida: 5.2 km»; si es una y completa una sesión, agrega
    «sesión cumplida»; varias: «Llegaron 2 corridas nuevas»). La clave es un hash de sus ids (sin ids de Garmin en claro). Nunca lanza."""
    try:
        if not nuevas:
            return 0
        ids = sorted(str(a["id"]) for a in nuevas)
        clave = "corrida:" + hashlib.sha256("|".join(ids).encode()).hexdigest()[:24]
        if len(nuevas) > 1:
            def texto(idioma):
                return i18n.t("notif.prueba_t", idioma), i18n.t("notif.corrida_varias_x", idioma, n=len(nuevas))
        else:
            metros = nuevas[0].get("distance")
            km = f"{metros / 1000:.1f}" if isinstance(metros, (int, float)) and not isinstance(metros, bool) and metros > 0 else None
            if _sesion_cumplida(db, settings, u, nuevas[0], ahora_utc):
                k = "notif.corrida_sesion_km_x" if km else "notif.corrida_sesion_x"
            else:
                k = "notif.corrida_km_x" if km else "notif.corrida_x"

            def texto(idioma):
                return i18n.t("notif.prueba_t", idioma), i18n.t(k, idioma, km=km)
        return push.notificar(db, settings, u, "corrida", texto, URL_HOY, "corrida", clave=clave, mandar=mandar)
    except Exception as e:   # noqa: BLE001
        log.warning("avisos: corrida (%s)", type(e).__name__)
        return 0


def corrida_llegada(db, request, u: Usuario, actividades: list, previas: set, avisar: bool, grupo: bool = True) -> None:
    """Lo que llama el tubo tras guardar la subida. `avisar` = el push personal «ya llegó tu corrida» (no en la primera subida ni
    si la persona pidió la sincronización); `grupo` = chat, push y ciudades del grupo (todo menos la primera subida: `previas`
    deja solo lo nuevo). Nunca lanza."""
    try:
        if not avisar and not grupo:
            return
        hoy = hora.hoy_de(request.app.state.reloj, crudo_de(db, u) or {})
        if avisar:
            corrida(db, request.app.state.settings, u, corridas_nuevas(db, u, actividades, previas, hoy), request.app.state.mandar_push,
                    request.app.state.reloj().astimezone(timezone.utc).replace(tzinfo=None))
        avisar_actividad(db, request, u, actividades_de_garmin(actividades, previas))
        chat_celebraciones(db, request, u, hoy)
    except Exception as e:   # noqa: BLE001
        log.warning("avisos: corrida llegada (%s)", type(e).__name__)


def chat_celebraciones(db, request, u: Usuario, hoy: date) -> int:
    """Semana completa, plan terminado, carrera y récord de hoy o ayer (`celebraciones` del data.json ya calculado, con ids estables)
    como automáticos del chat de sus grupos. Solo calcula si la persona comparte y tiene algún grupo sin pausa. Nunca lanza."""
    from . import calculo, chat   # aquí adentro: calculo -> cambios -> avisos; chat -> avisos
    try:
        if u.borrado is not None or not u.compartir_actividades or not db.scalar(
                select(MiembroGrupo.id).where(MiembroGrupo.usuario_id == u.id, MiembroGrupo.pausado.is_(False)).limit(1)):
            return 0
        dias = {hoy.isoformat(), (hoy - timedelta(days=1)).isoformat()}
        data = calculo.calcular_base(db, u, request.app.state.reloj().astimezone(timezone.utc).replace(tzinfo=None))
        n = 0
        for c in (data.get("celebraciones") or {}).get("hoy") or []:
            tipo = c.get("tipo")
            if tipo not in ("semana", "plan", "carrera", "record") or c.get("fecha") not in dias or not isinstance(c.get("id"), str):
                continue
            dato = {"tipo": tipo, "url": f"/#juntos/persona/{u.id}"}
            if tipo == "carrera":
                dato["km"] = c.get("km")
                if c.get("tiempo_s"):   # the race says its distance and time: «Daniela corrió su carrera: 10 km en 1:01:00»
                    dato["tiempo_s"] = int(c["tiempo_s"])
                _quitar_linea_de_corrida(db, u.id, c.get("km"))   # the plain «corrió 10 km» line of the same run would repeat it
            n += chat.auto(db, u.id, None, dato, f"u{u.id}:{c['id']}")
        return n
    except Exception as e:   # noqa: BLE001
        log.warning("avisos: celebraciones del chat (%s)", type(e).__name__)
        deshacer(db, "")
        return 0


def carrera_en_el_chat(db, u: Usuario, km: float, tiempo_s: float, si: bool) -> int:
    """The chat line of a run follows the by-hand «race» mark: marked, its «ran X km» line (the latest with those km, ±0.15) becomes the race
    line with the time; unmarked, the race lines with those km go back to the plain run line. Rewritten in place (same key, same place in the
    chat). Never raises; returns how many lines changed."""
    try:
        lineas = db.scalars(select(ChatMensaje).where(ChatMensaje.autor_id == u.id, ChatMensaje.clave.like(f"u{u.id}:%"))
                            .order_by(ChatMensaje.id.desc()).limit(40)).all()
        de, a = ("corrida", "carrera") if si else ("carrera", "corrida")
        cambiadas = 0
        vistos = set()
        for m in lineas:
            dato = m.dato or {}
            if dato.get("tipo") != de or not isinstance(dato.get("km"), (int, float)) or abs(float(dato["km"]) - km) > 0.15:
                continue
            if si and m.grupo_id in vistos:
                continue   # only the latest run with those km, per group
            vistos.add(m.grupo_id)
            nuevo = {k: x for k, x in dato.items() if k != "tiempo_s"} | {"tipo": a}
            if si and tiempo_s and tiempo_s > 0:
                nuevo["tiempo_s"] = int(tiempo_s)
            m.dato = nuevo
            cambiadas += 1
        db.commit()
        return cambiadas
    except Exception as e:   # noqa: BLE001
        log.warning("avisos: carrera en el chat (%s)", type(e).__name__)
        deshacer(db, "")
        return 0


def _quitar_linea_de_corrida(db, usuario_id: int, km) -> None:
    """Takes off the person's plain run line («corrió 10 km») that the race line replaces: the latest one with the race's km (±0.15)."""
    if not isinstance(km, (int, float)):
        return
    lineas = db.scalars(select(ChatMensaje).where(ChatMensaje.autor_id == usuario_id, ChatMensaje.clave.like(f"u{usuario_id}:a:%"))
                        .order_by(ChatMensaje.id.desc()).limit(20)).all()
    iguales = [m for m in lineas if (m.dato or {}).get("tipo") == "corrida" and abs(float((m.dato or {}).get("km") or 0) - km) <= 0.15]
    _quitar_mensajes(db, iguales)


def chat_actividades(db, u: Usuario, acts: list, hoy: date) -> int:
    """Corridas y caminatas de hoy o ayer como automáticos del chat (no las de importar historial). Nunca lanza."""
    from . import chat   # aquí adentro: chat -> avisos
    try:
        dias = {hoy, hoy - timedelta(days=1)}
        n = 0
        for a in acts:
            if a["fecha"] in dias and a["km"] > 0 and a["clase"] in ("correr", "caminar"):
                dato = {"tipo": "corrida" if a["clase"] == "correr" else "caminata", "km": round(a["km"], 2), "url": f"/#juntos/persona/{u.id}",
                        **({"ayer": True} if a["fecha"] != hoy else {})}   # a line written today about yesterday's activity says so
                n += chat.auto(db, u.id, None, dato, f"u{u.id}:a:{a['clave']}")
        return n
    except Exception as e:   # noqa: BLE001
        log.warning("avisos: actividades del chat (%s)", type(e).__name__)
        deshacer(db, "")
        return 0


# --- S4: avisos al grupo (actividades y ciudades del viaje) ---

TOPE_NOMBRES = 2   # «Ana, Lupe y 3 más»


def _url_grupo(recibe: Usuario, gid: int, sufijo: str = "") -> str:
    return f"/#juntos/{gid}{sufijo}"


def _de_pila(u: Usuario, idioma: str) -> str:
    return (u.nombre or "").strip() or i18n.t("notif.alguien", idioma)


def _grupos_activos(db, u: Usuario) -> list:
    """[(Grupo, [(MiembroGrupo, Usuario)])] de los grupos de `u` que no tiene en pausa."""
    out = []
    for g in db.scalars(select(Grupo).join(MiembroGrupo, MiembroGrupo.grupo_id == Grupo.id)
                        .where(MiembroGrupo.usuario_id == u.id, MiembroGrupo.pausado.is_(False)).order_by(Grupo.id)):
        out.append((g, grupos.miembros_de(db, g.id)))
    return out


def _texto_del_dia(db, miembros, hoy: date, recibe_id: int, idioma: str) -> str:
    """Lo que hizo el grupo hoy, armado desde la base (quienes comparten y no pausaron; sin quien recibe)."""
    from . import viaje_km
    ocultos = blocked_with(db, recibe_id)   # the receiver never reads the name of someone they blocked (or who blocked them)
    quienes = {u.id: u for m, u in miembros if not m.pausado and u.compartir_actividades and u.id != recibe_id and u.id not in ocultos}
    por = viaje_km.con_clase(db, list(quienes), hoy)
    gente = []
    for uid, u in quienes.items():
        hoy_km = [(c, km) for f, c, km in por.get(uid, []) if f == hoy]
        if hoy_km:
            gente.append((_de_pila(u, idioma), {c for c, _ in hoy_km}, sum(km for _, km in hoy_km)))
    gente.sort(key=lambda x: x[0].casefold())
    clases = set().union(*(c for _, c, _ in gente)) if gente else set()
    modo = next(iter(clases)) if len(clases) == 1 else "mixto"
    km = f"{sum(k for _, _, k in gente):.1f}"
    if len(gente) == 1:
        return i18n.t(f"notif.grupo_uno_{modo}_x", idioma, nombre=gente[0][0], km=km)
    nombres = [n for n, _, _ in gente]
    if len(nombres) == 2:
        quien = i18n.t("notif.grupo_y_x", idioma, a=nombres[0], b=nombres[1])
    else:
        quien = i18n.t("notif.grupo_mas_x", idioma, a=nombres[0], b=nombres[1], n=len(nombres) - TOPE_NOMBRES)
    return i18n.t(f"notif.grupo_varios_{modo}_x", idioma, nombres=quien, km=km)


def actividad_grupo(db, settings, usuario: Usuario, acts: list, hoy: date, mandar=None) -> int:
    """Una caminata o corrida nueva de `usuario` (`acts`: [{clave, fecha, clase, km}]; solo las de hoy avisan) avisa a los demás de cada
    grupo suyo sin pausa, con el texto del día (si varias personas se movieron hoy, uno que las junta). Nada si no comparte actividades.
    `tag` por grupo y día: reemplaza el anterior en el teléfono; `clave` por actividad. Un solo lote de envío. Nunca lanza."""
    try:
        acts = [a for a in acts if a["fecha"] == hoy and a["km"] > 0]
        if not acts or not settings.cookie_segura or usuario.borrado is not None or not usuario.compartir_actividades:
            return 0
        huella = hashlib.sha256("|".join(sorted(a["clave"] for a in acts)).encode()).hexdigest()[:20]
        avisos = []
        bloqueados = blocked_with(db, usuario.id)
        for g, miembros in _grupos_activos(db, usuario):
            for m, u in miembros:
                if m.pausado or u.id == usuario.id or u.id in bloqueados:
                    continue
                texto = lambda idioma, gn=g.nombre, ms=miembros, uid=u.id: (gn, _texto_del_dia(db, ms, hoy, uid, idioma))   # noqa: E731
                avisos.append(push.Aviso(u, "grupo", texto, _url_grupo(u, g.id), f"grupo-{g.id}-{hoy.isoformat()}", f"grupoact:{g.id}:{huella}"))
        return push.notificar_varios(db, settings, avisos, mandar) if avisos else 0
    except Exception as e:   # noqa: BLE001
        log.warning("avisos: actividad de grupo (%s)", type(e).__name__)
        deshacer(db, "")
        return 0


def entrada_grupo(db, settings, nuevo: Usuario, grupo: Grupo, mandar=None) -> int:
    """Someone joined: the other members of the group who are not paused (and nobody blocked either way) get the `grupo` push, with
    `tag` per group (a newer one replaces it on the phone). Nothing if the newcomer does not share activities. Never raises."""
    try:
        if not settings.cookie_segura or nuevo.borrado is not None or not nuevo.compartir_actividades:
            return 0
        bloqueados = blocked_with(db, nuevo.id)
        avisos = []
        for m, u in grupos.miembros_de(db, grupo.id):
            if m.pausado or u.id == nuevo.id or u.id in bloqueados:
                continue
            texto = lambda idioma, gn=grupo.nombre: (gn, i18n.t("notif.grupo_entro_x", idioma, nombre=_de_pila(nuevo, idioma)))   # noqa: E731
            avisos.append(push.Aviso(u, "grupo", texto, _url_grupo(u, grupo.id), f"grupo-{grupo.id}-entro", f"entro:{grupo.id}:{nuevo.id}"))
        return push.notificar_varios(db, settings, avisos, mandar) if avisos else 0
    except Exception as e:   # noqa: BLE001
        log.warning("avisos: entrada al grupo (%s)", type(e).__name__)
        deshacer(db, "")
        return 0


def _paradas_de(pais: str, ruta_id: str, sentido: str, idioma: str, km_ruta: float | None) -> dict | None:
    """La ruta del viaje de grupo vista en su sentido (en el regreso, al revés), con los nombres en `idioma` y el largo con el que empezó
    el viaje (`km_ruta`, el de sus tramos; nulo = de antes de los niveles)."""
    from dashboard import viaje as v
    from . import viaje_largo
    import viaje as datos_viaje
    ruta = viaje_largo.ruta_en(pais, ruta_id, km_ruta, True, idioma)
    if ruta is not None and sentido == "regreso":
        ruta = v.al_reves(datos_viaje.cargar(pais, idioma)["inicio"], ruta)[1]
    return ruta


def _km_antes(d, usuario_id: int, tramos: list, acts: list) -> float:
    """Los km del grupo en esa ruta justo antes de las actividades nuevas (se quitan de las de quien las hizo)."""
    lista = list(d.acts.get(usuario_id, []))
    de_mas = 0.0
    for a in acts:
        i = next((i for i, (f, km) in enumerate(lista) if f == a["fecha"] and abs(km - a["km"]) < 1e-3), None)
        if i is None:
            de_mas += a["km"]
        else:
            lista.pop(i)
    d.acts[usuario_id] = lista
    return max(0.0, sum(d.km_vivo(t) for t in tramos) - de_mas)


def ciudades(db, settings, usuario: Usuario, acts: list, hoy: date, mandar=None) -> int:
    """Si los km nuevos de `usuario` hacen cruzar al grupo una parada de su viaje: «¡Pasaron por X!» y, al llegar, «¡Llegaron a X!» (y se da
    el sello). A todos los del grupo sin pausa (también a quien los hizo), una sola vez por lugar y sentido. Nunca lanza."""
    try:
        acts = [a for a in acts if a["km"] > 0]
        if not acts or not settings.cookie_segura:
            return 0
        from . import viaje_grupo as vg
        avisos, en_chat = [], []
        for g, miembros in _grupos_activos(db, usuario):
            viaje = vg.viaje_de(db, g.id)
            if viaje is None or viaje.ruta is None:
                continue
            sentido, ruta_id = viaje.sentido or "ida", viaje.ruta
            d = vg._Datos(db, viaje, g.id)
            tramos = vg._de_la_ruta(d.tramos, ruta_id, sentido)
            if not any(t.usuario_id == usuario.id and not t.cerrado for t in tramos):
                continue
            despues = sum(d.km_vivo(t) for t in tramos)
            antes = _km_antes(d, usuario.id, tramos, acts)
            pais = viaje.pais
            km_ruta = tramos[-1].km_ruta
            base = _paradas_de(pais, ruta_id, sentido, "es", km_ruta)
            if base is None:
                continue
            cruzadas = [p for p in base["paradas"] if antes + 1e-6 < p["km"] <= despues + 1e-6]
            if not cruzadas:
                continue
            ultima = cruzadas[-1]
            llego = ultima is base["paradas"][-1]
            siguiente = None if llego else next(p for p in base["paradas"] if p["km"] > ultima["km"])
            falta = round(siguiente["km"] - despues, 1) if siguiente else 0.0
            if llego:
                vg.revisar(db, g.id, hoy)
            vuelta = min(t.id for t in tramos)   # the lap in course: a route done again says its cities again
            clave = f"grupo:{g.id}:{ruta_id}:{sentido}:v{vuelta}:{ultima['id']}"
            en_chat.append((g.id, {"tipo": "llegada" if llego else "ciudad", "url": f"/#juntos/{g.id}/viaje",
                                   **{k: next(p["nombre"] for p in _paradas_de(pais, ruta_id, sentido, i, km_ruta)["paradas"] if p["id"] == ultima["id"])
                                      for k, i in (("lugar", "es"), ("lugar_en", "en"))}}, clave))
            for m, u in miembros:
                if m.pausado:
                    continue

                def texto(idioma, pais=pais, ruta_id=ruta_id, sentido=sentido, km_ruta=km_ruta, uid=ultima["id"], llego=llego, sid=siguiente["id"] if siguiente else None, falta=falta, gn=g.nombre):
                    nombres = {p["id"]: p["nombre"] for p in _paradas_de(pais, ruta_id, sentido, idioma, km_ruta)["paradas"]}
                    if llego:
                        return gn, i18n.t("notif.grupo_llegaron_x", idioma, lugar=nombres[uid])
                    return gn, i18n.t("notif.grupo_pasaron_x", idioma, lugar=nombres[uid], km=f"{falta:g}", siguiente=nombres[sid])
                avisos.append(push.Aviso(u, "grupo_hitos", texto, _url_grupo(u, g.id), f"grupo-{g.id}-lugar", clave))
        from . import chat   # aquí adentro: chat -> avisos
        for gid, dato, clave in en_chat:   # sin autor: lo ve todo el grupo (también quien tiene la pausa; ella solo calla lo suyo)
            chat.auto(db, None, [gid], dato, clave)
        return push.notificar_varios(db, settings, avisos, mandar) if avisos else 0
    except Exception as e:   # noqa: BLE001
        log.warning("avisos: ciudades del grupo (%s)", type(e).__name__)
        deshacer(db, "")
        return 0


def revisar_viajes_y_premios(db, u: Usuario, hoy: date) -> None:
    """Arrivals first (the personal trip and each group trip of `u`, which only happen when somebody looks) and then the stored prizes, so a
    prize is stored when the activity that earned it is saved, dated the day it was earned. Never raises."""
    try:
        from . import viaje_estado, viaje_grupo as vg
        viaje_estado.revisar(db, u, hoy)
        viaje_estado.auto_iniciar(db, u, hoy)
        for gid in db.scalars(select(MiembroGrupo.grupo_id).where(MiembroGrupo.usuario_id == u.id)).all():
            vg.revisar(db, gid, hoy)
            vg.auto_iniciar(db, gid, hoy)
    except Exception as e:   # noqa: BLE001
        log.warning("avisos: llegadas (%s)", type(e).__name__)
        deshacer(db, "")
    premios.revisar_tras_actividad(db, u.id, hoy)   # dances B2: stored prizes (never raises)


def avisar_actividad(db, request, u: Usuario, acts: list) -> None:
    """Lo que llaman los guardados (caminata, actividad a mano, subida de Garmin) tras su commit: avisos de actividad y de ciudad al grupo.
    `acts`: [{clave, fecha, clase «correr»|«caminar», km}]. Nunca lanza ni frena el guardado."""
    try:
        st = request.app.state
        if not acts:
            return
        hoy = hora.hoy_de(st.reloj, crudo_de(db, u) or {})
        chat_actividades(db, u, acts, hoy)
        if st.settings.cookie_segura:
            ciudades(db, st.settings, u, acts, hoy, st.mandar_push)   # before the arrivals are stored: «¡Llegaron a X!» needs the trip still going
            actividad_grupo(db, st.settings, u, acts, hoy, st.mandar_push)
        revisar_viajes_y_premios(db, u, hoy)
    except Exception as e:   # noqa: BLE001
        log.warning("avisos: grupo (%s)", type(e).__name__)
        deshacer(db, "")


def _quitar_mensajes(db, mensajes: list) -> None:
    ids = [m.id for m in mensajes]
    if ids:
        db.execute(delete(ChatReaccion).where(ChatReaccion.mensaje_id.in_(ids)))
        db.execute(delete(ChatMensaje).where(ChatMensaje.id.in_(ids)))


def _ciudades_al_corregir(db, usuario: Usuario) -> None:
    """After a correction: the «Pasaron por X» / «Llegaron a X» lines of each group's trip in course that sit beyond where the group now is
    (and were written during this lap) are taken off. A later real crossing writes them again."""
    from . import viaje_grupo as vg
    for g, _ in _grupos_activos(db, usuario):
        viaje = vg.viaje_de(db, g.id)
        if viaje is None or viaje.ruta is None:
            continue
        sentido = viaje.sentido or "ida"
        d = vg._Datos(db, viaje, g.id)
        tramos = vg._de_la_ruta(d.tramos, viaje.ruta, sentido)
        base = _paradas_de(viaje.pais, viaje.ruta, sentido, "es", tramos[-1].km_ruta) if tramos else None
        if base is None or not tramos:
            continue
        km = sum(d.km_vivo(t) for t in tramos)
        mas_alla = {p["id"] for p in base["paradas"] if p["km"] > km + 1e-6}
        prefijo = f"grupo:{g.id}:{viaje.ruta}:{sentido}:v{min(t.id for t in tramos)}:"
        escritos = db.scalars(select(ChatMensaje).where(ChatMensaje.grupo_id == g.id, ChatMensaje.clave.like(prefijo + "%"),
                                                       ChatMensaje.creado >= min(t.creado for t in tramos)))
        _quitar_mensajes(db, [m for m in escritos if m.clave[len(prefijo):] in mas_alla])


def actividad_corregida(db, usuario: Usuario, clave: str, clase: str | None = None, km: float | None = None) -> None:
    """Call after a manual activity was edited (`clase`, `km` = its new values) or deleted (`km` None): its automatic chat line («María caminó
    52.0 km») is rewritten with the new km or taken off (also when it stopped being a run or a walk), and the group's city lines beyond where
    the group now is go too. Commits; never raises."""
    try:
        linea = f"u{usuario.id}:a:{clave}"
        lineas = list(db.scalars(select(ChatMensaje).where(ChatMensaje.clave == linea)))
        if km and km > 0 and clase in ("correr", "caminar"):
            for m in lineas:
                m.dato = {**(m.dato or {}), "tipo": "corrida" if clase == "correr" else "caminata", "km": round(km, 2)}
        else:
            _quitar_mensajes(db, lineas)
        db.flush()
        _ciudades_al_corregir(db, usuario)
        db.commit()
    except Exception as e:   # noqa: BLE001
        log.warning("avisos: corrección de actividad (%s)", type(e).__name__)
        deshacer(db, "")


def actividades_de_garmin(actividades: list, previas: set) -> list:
    """Las caminatas y corridas del paquete que no estaban en la base, como las espera `avisar_actividad`."""
    from . import viaje_km
    vistas, salida = set(), []
    for a in actividades or []:
        i = str(a.get("id"))
        tipo = (a.get("activityType") or {}).get("typeKey")
        metros, ini = a.get("distance"), str(a.get("startTimeLocal") or "")[:10]
        if i in previas or i in vistas or tipo not in viaje_km.CORRER + viaje_km.CAMINAR or not isinstance(metros, (int, float)) or metros <= 0:
            continue
        vistas.add(i)
        try:
            fecha = date.fromisoformat(ini)
        except ValueError:
            continue
        salida.append({"clave": "g" + hashlib.sha256(i.encode()).hexdigest()[:16], "fecha": fecha, "clase": viaje_km._clase(tipo), "km": metros / 1000})
    return salida


# --- N4: te faltan sesiones (una vez por semana, lo dispara `python -m web.cli notificar-semana`) ---

MARCAS_SIN_AVISO = ("enfermedad", "lesion", "viaje")   # the week marks of `construir/semanas.marcas_semana` that pause the plan or take the person away
TARJETAS_SIN_AVISO = ("sin_plan", "plan_terminado", "pausa")


def pendientes_semana(data: dict):
    """(lunes ISO, sesiones pendientes) de la semana en curso, o None si no toca avisar: sin plan, plan terminado o en pausa,
    semana marcada con enfermedad/lesión/viaje, o nada pendiente. Solo lee el `data.json` ya calculado (las reglas viven en el motor)."""
    if ((data.get("hoy") or {}).get("tarjeta") or {}).get("tipo") in TARJETAS_SIN_AVISO:
        return None
    semanas, idx = data.get("semanas_hoy") or [], data.get("semana_hoy_idx") or 0
    actual = semanas[idx] if 0 <= idx < len(semanas) else None
    if not actual or not actual.get("plan") or actual.get("estado") != "actual":
        return None
    marcada = next((w for w in (data.get("plan") or {}).get("semanas") or [] if w.get("n") == actual.get("n")), None) or {}
    if set(marcada.get("marcas") or [marcada.get("marca")]) & set(MARCAS_SIN_AVISO):
        return None
    n = sum(1 for s in actual.get("sesiones") or [] if s.get("estado") == "pendiente")
    return (actual["inicio"], n) if n else None


def aviso_semana(u: Usuario, lunes: str, n: int) -> push.Aviso:
    def texto(idioma):
        return i18n.t("notif.prueba_t", idioma), i18n.t("notif.semana_uno_x" if n == 1 else "notif.semana_x", idioma, n=n)
    return push.Aviso(u, "semana", texto, URL_HOY, "semana", clave=f"semana:{lunes}")


ALCANCE_MIN_KM = 5.0     # a next stop at most this far counts as «within reach» for people without a plan
DIAS_PROMEDIO = 28       # window for the average distance of an active day


def sin_plan(data: dict) -> bool:
    return bool((data.get("ui") or {}).get("sin_plan")) or ((data.get("hoy") or {}).get("tarjeta") or {}).get("tipo") in ("sin_plan", "plan_terminado")


def alcance_km(actividades: list) -> float:
    """How far a next stop may be to deserve a nudge: twice the average distance of an active day (`actividades` = [(fecha, km)]), at least 5 km."""
    por_dia: dict = {}
    for f, km in actividades:
        por_dia[f] = por_dia.get(f, 0.0) + km
    return max(ALCANCE_MIN_KM, 2 * sum(por_dia.values()) / len(por_dia)) if por_dia else ALCANCE_MIN_KM


def parada_cercana(data: dict, actividades: list):
    """(lunes ISO, km, lugar) de la siguiente parada del viaje personal si está a su alcance; None si no hay viaje en camino o está lejos.
    Solo para quien no tiene plan: una sola invitación amable, nunca un reproche por no haber salido."""
    viaje = (data.get("ui") or {}).get("viaje") or {}
    falta = viaje.get("falta")
    semanas, idx = data.get("semanas_hoy") or [], data.get("semana_hoy_idx") or 0
    if viaje.get("estado") != "en_camino" or not falta or not 0 <= idx < len(semanas) or falta["km"] > alcance_km(actividades):
        return None
    return semanas[idx]["inicio"], falta["km"], falta["lugar"]


def aviso_cerca(u: Usuario, lunes: str, km: float, lugar: str) -> push.Aviso:
    def texto(idioma):
        return i18n.t("notif.prueba_t", idioma), i18n.t("notif.semana_cerca_x", idioma, km=round(km, 1), lugar=lugar)
    return push.Aviso(u, "semana", texto, URL_HOY, "semana", clave=f"semana:{lunes}")


def _con_push(db, tipo: str) -> list:
    """Ids de quienes pueden recibir ese tipo: notificaciones encendidas, algún canal vigente (navegador o token de la app nativa,
    ligados a una sesión viva) y el tipo sin apagar (consulta barata)."""
    from .modelos import Dispositivo, NotificacionApagada, Sesion, SuscripcionPush
    ids = set()
    for canal in (SuscripcionPush, Dispositivo):
        ids.update(db.scalars(
            select(Usuario.id).join(canal, canal.usuario_id == Usuario.id)
            .join(Sesion, Sesion.id == canal.sesion_id)
            .where(Usuario.borrado.is_(None), Usuario.notificaciones.is_(True), Sesion.usuario_id == Usuario.id, Sesion.expira > ahora())
            .where(or_(Usuario.notificaciones_pausa_hasta.is_(None), Usuario.notificaciones_pausa_hasta <= ahora()))   # not paused
            .where(~select(NotificacionApagada.usuario_id).where(NotificacionApagada.usuario_id == Usuario.id, NotificacionApagada.tipo == tipo).exists())))
    return sorted(ids)


def semana(db, settings, ahora_utc=None, ensayo: bool = False, mandar=None) -> dict:
    """Aviso semanal «Te faltan N sesiones». Devuelve SOLO cuentas: revisadas, con_pendientes, avisadas, errores.
    Primero filtra por notificaciones encendidas y suscripción vigente (consulta barata) y solo calcula a esas personas. Con `ensayo` no manda ni guarda nada.
    Idempotente: la clave `semana:<lunes>` impide repetir. Una persona que falla (log solo con el tipo de error) no detiene a las demás."""
    from . import calculo, viaje_km
    cuentas = {"revisadas": 0, "con_pendientes": 0, "avisadas": 0, "errores": 0}
    ahora_utc = ahora_utc or ahora()
    ids = _con_push(db, "semana")
    for uid in ids:
        cuentas["revisadas"] += 1
        try:
            u = db.get(Usuario, uid)
            data = calculo.calcular(db, u, ahora_utc=ahora_utc)
            p = pendientes_semana(data)
            aviso = aviso_semana(u, *p) if p is not None else None
            if aviso is None and sin_plan(data):   # no plan: at most one nudge, and only when the next stop is within reach
                data = calculo.calcular(db, u, ahora_utc=ahora_utc, viaje=True)
                hoy = hora_local(db, uid, ahora_utc).date()
                cerca = parada_cercana(data, viaje_km.de_persona(db, uid, hoy - timedelta(days=DIAS_PROMEDIO)))
                aviso = aviso_cerca(u, *cerca) if cerca else None
            if aviso is None:
                continue
            cuentas["con_pendientes"] += 1
            if not ensayo and push.notificar_varios(db, settings, [aviso], mandar):
                cuentas["avisadas"] += 1
        except Exception as e:   # noqa: BLE001
            cuentas["errores"] += 1
            deshacer(db, "avisos: semana", e, log)
    return cuentas


# --- «Tu semana» del domingo (cada hora del domingo y la madrugada del lunes UTC: `python -m web.cli notificar-domingo`) ---

HORA_DOMINGO = 19   # hora local de la persona


def hora_local(db, usuario_id: int, ahora_utc):
    """Fecha y hora local de la persona (su zona de `ajustes`; sin ajustes, Mérida). Lectura barata: no calcula nada."""
    from .modelos import Ajustes
    aj = db.get(Ajustes, usuario_id)
    return hora.local(ahora_utc, hora.zona_de(aj.config if aj else None))


def texto_domingo(ts: dict, idioma: str) -> tuple[str, str]:
    """(título, cuerpo) de «Tu semana» a partir de `hoy.tu_semana`; siempre en positivo, une con « · » lo que haya."""
    partes = []
    c = ts.get("carrera")
    if c:   # the goal race of the week leads the notice
        partes.append(i18n.t("notif.domingo_carrera", idioma, marca=c["marca"], tiempo=c["tiempo"]) if c.get("marca")
                      else i18n.t("notif.domingo_carrera_km", idioma, km=round(c["distancia_km"], 1), tiempo=c["tiempo"]))
    total = ts.get("sesiones_total")
    libre = not total and not ts.get("corridas")   # walker or no plan: days active and km walked + run
    if total:
        partes.append(i18n.t("sitio.ts.sesiones", idioma, a=ts.get("sesiones_hechas") or 0, b=total))
    elif ts.get("corridas"):
        partes.append(i18n.t("notif.domingo_corrida_uno" if ts["corridas"] == 1 else "notif.domingo_corridas_x", idioma, n=ts["corridas"]))
    elif ts.get("dias_activos"):
        partes.append(i18n.t("notif.domingo_dias_1" if ts["dias_activos"] == 1 else "notif.domingo_dias_n", idioma, n=ts["dias_activos"]))
    if ts.get("km"):
        partes.append(i18n.t("notif.domingo_km_semana_x" if libre else "notif.domingo_km_x", idioma, km=round(ts["km"], 1)))
    if ts.get("corridas") and ts.get("caminatas"):   # the walks come apart: «5 corridas · 44 km · + 1 caminata · 3 km»
        partes.append(i18n.t("sitio.ts.camina_1" if ts["caminatas"] == 1 else "sitio.ts.camina_n", idioma, n=ts["caminatas"],
                             km=round(ts.get("km_caminatas") or 0, 1)))
    v = ts.get("viaje")
    if v:
        partes.append(i18n.t("sitio.ts.viaje", idioma, km=round(v["km"], 1), lugar=v["lugar"]))
    if ts.get("viaje_espera"):
        partes.append(i18n.t("notif.domingo_viaje_espera", idioma))
    d = ts.get("destacado")
    if d:
        partes.append(i18n.t("sitio.ts.record", idioma, marca=d["marca"]) if d["tipo"] == "record"
                      else i18n.t("sitio.ts.larga", idioma, km=round(d["km"], 1)) if d["tipo"] == "larga" else i18n.t("sitio.ts.completa", idioma))
    return i18n.t("sitio.ts.titulo", idioma), " · ".join(partes)


def aviso_domingo(u: Usuario, ts: dict) -> push.Aviso:
    return push.Aviso(u, "domingo", lambda idioma: texto_domingo(ts, idioma), "/#hoy", "domingo", clave=f"domingo:{ts['inicio']}")


def domingo(db, settings, ahora_utc=None, ensayo: bool = False, mandar=None) -> dict:
    """Aviso «Tu semana» del domingo a las 19:00 locales de cada quien. Devuelve SOLO cuentas: revisadas, fuera_de_hora, avisadas, errores.
    Se corre cada hora: filtra barato por notificaciones, suscripción y tipo; luego, ANTES de calcular, mira la hora local (domingo y >= 19)
    y solo entonces calcula `hoy.tu_semana`. Idempotente por la clave `domingo:<lunes>`. Con `ensayo` no manda ni guarda nada.
    Una persona que falla (log solo con el tipo de error) no detiene a las demás."""
    from . import calculo
    cuentas = {"revisadas": 0, "fuera_de_hora": 0, "avisadas": 0, "errores": 0}
    ahora_utc = ahora_utc or ahora()
    for uid in _con_push(db, "domingo"):
        cuentas["revisadas"] += 1
        try:
            local = hora_local(db, uid, ahora_utc)
            if local.weekday() != 6 or local.hour < HORA_DOMINGO:
                cuentas["fuera_de_hora"] += 1
                continue
            u = db.get(Usuario, uid)
            ts = (calculo.calcular(db, u, ahora_utc=ahora_utc, viaje=True).get("hoy") or {}).get("tu_semana")
            if ts and not ensayo and push.notificar_varios(db, settings, [aviso_domingo(u, ts)], mandar):
                cuentas["avisadas"] += 1
        except Exception as e:   # noqa: BLE001
            cuentas["errores"] += 1
            deshacer(db, "avisos: domingo", e, log)
    return cuentas
