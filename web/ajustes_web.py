"""Páginas de edición: /ajustes (lo que hacía /ajustar), /historial (con deshacer) y /cuerpo (InBody).
Cada ruta existe para uno mismo (`/ajustes`) y para el atleta de un coach (`/a/<id>/ajustes`); `resolver` decide con
`puede_editar` y responde 404 si no hay acceso (no confirma que exista)."""
import copy
from collections import Counter
from datetime import date
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from dashboard import i18n
from dashboard.ajustes import SENSORES, ConfigError, normalizar_config
from dashboard.fechas import ZONA_DEFAULT

from . import app_nativa, cambios, grupos, hora, primer_inicio, tube_farewell, unidades_web, uso, watch_warnings
from . import cuerpo_forma as cf
from . import cuerpo_importar as ci
from . import formatos
from .deps import actual, fecha_texto, formulario, get_db, render
from .moderation import blocks as moderation_blocks
from .modelos import Cambio, Subida, Usuario, ahora
from .errores import ErrorT, texto
from .onboarding import ZONAS
from .atleta import crudo_de, prefijo, resolver

ETIQUETAS = {"titulo": "el título", "timezone": "la zona horaria", "edad": "la edad", "max_hr": "la FC máxima",
             "sensor": "el sensor"}
# Dónde mostrar un error de `normalizar_config`: (fragmento del mensaje, campo del formulario)
ERROR_CAMPO = [("zona", "zona"), ("fc_max", "fc_max"), ("edad", "edad"), ("sensor", "sensor")]


# --- formulario de ajustes <-> crudo ---

def valores_form(crudo: dict, atleta: Usuario) -> dict:
    perfil = crudo.get("perfil") or {}
    cfg = normalizar_config({**crudo, "perfil": {**perfil, "sensor": perfil.get("sensor") or atleta.sensor or "banda"}})
    return {"titulo": perfil.get("titulo", "Mi entreno"), "zona": perfil.get("zona_horaria", ZONA_DEFAULT),
            "edad": perfil.get("edad") or "", "fc_max": perfil.get("fc_max") or "", "sensor": cfg["sensor"]}


def _entero(f, campo: str, nombre: str, vacio_ok: bool = False):
    v = str(f.get(campo, "")).strip()
    if not v and vacio_ok:
        return None
    try:
        n = int(v)
    except ValueError:
        raise ErrorT("err.entero", campo if campo in ("edad", "fc_max") else None, nombre="@campo." + nombre) from None
    if n <= 0:
        raise ErrorT("err.mayor0", campo if campo in ("edad", "fc_max") else None, nombre="@campo." + nombre)
    return n


def crudo_general(crudo: dict, f) -> dict:
    """Parte «general» de Ajustes: perfil, actividades, cuerpo. No toca nada de la corrida (eso es «Ajustar mi plan»)."""
    nuevo = copy.deepcopy(crudo)
    perfil, act = (nuevo.setdefault(k, {}) for k in ("perfil", "actividades"))
    zona = str(f.get("zona", "")).strip()
    try:
        ZoneInfo(zona)
    except Exception:
        raise ErrorT("err.zona", "zona", zona=zona) from None
    titulo = str(f.get("titulo", "")).strip()
    if titulo.casefold() in {i18n.t("sitio.titulo_defecto", i).casefold() for i in ("es", "en")}:   # the factory title, shown translated
        titulo = ""
    perfil["titulo"] = (titulo or "Mi entreno")[:60]
    perfil["zona_horaria"] = zona
    # el sensor ya no se pide: se detecta por actividad (banda o muñeca); el valor guardado queda de respaldo
    sensor = f.get("sensor") or perfil.get("sensor") or "banda"
    if sensor not in SENSORES:
        raise ErrorT("err.sensor", "sensor")
    perfil["sensor"] = sensor
    # las categorías de actividad ya no se eligen (se usan todas); las propias de configs viejas se conservan tal cual
    return nuevo


def diferencias(viejo: dict, nuevo: dict) -> list[str]:  # etiquetas en español (para el historial y el MCP)
    a, b = normalizar_config(viejo), normalizar_config(nuevo)
    return [ETIQUETAS[k] for k in ETIQUETAS if a.get(k) != b.get(k)]


def contexto_ajustes(db, atleta: Usuario, usuario: Usuario, crudo: dict, valores: dict | None = None, **extra) -> dict:
    return {"atleta": atleta, "pref": prefijo(usuario, atleta), "v": valores or valores_form(crudo, atleta), "zonas":
            sorted(set(ZONAS) | {(crudo.get("perfil") or {}).get("zona_horaria", ZONA_DEFAULT)}),
            "sensores": SENSORES, "errores": {}, "error": None,
            "letra_fila": atleta.id == usuario.id, "unidad_fila": atleta.id == usuario.id, "unidad_cuenta": unidades_web.de_cuenta(atleta), **extra}


def campo_del_error(mensaje: str):
    return next((c for frag, c in ERROR_CAMPO if frag in mensaje), None)


def hace_texto(t, desde) -> str:
    seg = max(0, int((ahora() - desde).total_seconds()))
    if seg < 90:
        return t("sitio.hace_momento")
    if seg < 3600 * 2:
        return t("sitio.hace_min", n=seg // 60)
    if seg < 86400 * 2:
        return t("sitio.hace_h", n=seg // 3600)
    return t("sitio.hace_d", n=seg // 86400)


def desconectar_garmin(db: Session, u: Usuario, descripcion: str = "Garmin desconectado") -> None:
    """Suelta la conexión con la copia de GitHub (repo, instalación, historial pendiente). Los datos se quedan. No hace commit."""
    antes = {"repo": u.repo, "repo_id": u.repo_id, "gh_instalacion": u.gh_instalacion}
    u.repo = u.repo_id = u.gh_instalacion = None
    u.historial_pendiente, u.historial_hasta = False, None
    db.add(Cambio(atleta_id=u.id, autor_id=None, via="sistema", visto=True, descripcion=descripcion,
                  antes=antes, despues={"repo": None, "repo_id": None}))


def contexto_garmin(db: Session, u: Usuario, t, settings) -> dict:
    """Estado de la sección «Garmin» de Ajustes: sin_conectar | con_app | sin_app."""
    ultima = db.scalar(select(func.max(Subida.fecha)).where(Subida.usuario_id == u.id, Subida.ok.is_(True)))
    app = bool(settings.app_github)
    if not u.repo_id:
        estado = "sin_conectar"
    elif u.gh_instalacion and app:
        estado = "con_app"
    else:
        estado = "sin_app" if app else "solo_estado"
    return {"estado": estado, "repo": u.repo, "ultima": hace_texto(t, ultima) if ultima else None}

router = APIRouter()


def pantalla_ajustes(request, usuario, db, atleta_id, **extra):
    atleta, redir = resolver(db, usuario, atleta_id)
    if redir:
        return redir
    crudo = crudo_de(db, atleta)
    if crudo is None:
        return render(request, "ajustes_sin_plan.html", atleta=atleta, pref=prefijo(usuario, atleta),
                      letra_fila=atleta.id == usuario.id, unidad_fila=atleta.id == usuario.id, unidad_cuenta=unidades_web.de_cuenta(atleta),
                      ok=request.query_params.get("ok"),
                      **garmin_extra(request, db, usuario, atleta), **bloqueos_extra(db, usuario, atleta, request))
    return render(request, "ajustes.html", **contexto_ajustes(db, atleta, usuario, crudo, ok=request.query_params.get("ok"),
                  **garmin_extra(request, db, usuario, atleta), **bloqueos_extra(db, usuario, atleta, request), **extra))

def bloqueos_extra(db, usuario, atleta, request) -> dict:
    """The people this person blocked, to unblock them (only on their own Ajustes; a coach never sees them)."""
    if atleta.id != usuario.id:
        return {}
    return {"bloqueados": [{"id": u.id, "nombre": grupos.nombre_de(u)} for u in moderation_blocks.blocked_by(db, usuario.id)],
            "desbloqueado": request.query_params.get("desbloqueado") == "1"}

def garmin_extra(request, db, usuario, atleta) -> dict:
    if atleta.id != usuario.id:   # un coach viendo a su atleta no ve ni toca su conexión
        return {}
    tubo = bool(atleta.repo_id or atleta.gh_instalacion)   # deprecated: only who is still connected sees it, to disconnect
    farewell = tube_farewell.state(db, atleta, request.app.state.reloj())
    in_app = app_nativa.es_app(request)
    missing = in_app and watch_warnings.something_missing(db, atleta.id, hora.hoy_de(request.app.state.reloj, crudo_de(db, atleta)))
    return {"tube_farewell": tube_farewell.GUIDE_URL if farewell else None, "fuentes_fila": in_app, "fuentes_dot": missing, "garmin": contexto_garmin(db, atleta, request.state.t, request.app.state.settings) if tubo else None,
            "garmin_aviso": request.query_params.get("garmin")}

@router.get("/ajustes")
def ajustes_get(request: Request, usuario=Depends(actual), db=Depends(get_db)):
    if usuario is not None:
        uso.contar_pantalla(request, db, usuario, "ajustes")
    return pantalla_ajustes(request, usuario, db, None)

@router.get("/a/{atleta_id}/ajustes")
def ajustes_get_atleta(request: Request, atleta_id: int, usuario=Depends(actual), db=Depends(get_db)):
    return pantalla_ajustes(request, usuario, db, atleta_id)

@router.post("/ajustes/garmin/desconectar")
def ajustes_garmin_desconectar(request: Request, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    """«Sí, desconectar»: solo la propia persona. Los datos se quedan; se pierde el vínculo con la copia y la app."""
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    if usuario.repo_id or usuario.gh_instalacion:
        desconectar_garmin(db, usuario)
        db.commit()
    return RedirectResponse("/ajustes?garmin=desconectado", 303)

@router.post("/ajustes/compartir")
def ajustes_compartir(request: Request, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    """Los dos interruptores sociales (actividades y plan). Solo la propia persona: un coach no los cambia."""
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    usuario.compartir_actividades = form.get("compartir_actividades") == "1"
    usuario.compartir_plan = form.get("compartir_plan") == "1"
    usuario.buscable_por_nombre = form.get("buscable_por_nombre") == "1"
    db.commit()
    return RedirectResponse("/ajustes?ok=1", 303)

@router.post("/ajustes/plan")
def ajustes_plan(request: Request, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    """«Quiero un plan de running» (lleva a /plan/nuevo) o «Quitar mi plan» (sin_plan=True;
    el plan guardado se queda). Solo la propia persona."""
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    if form.get("accion") == "quitar":
        usuario.sin_plan = True
        db.commit()
        return RedirectResponse("/", 303)
    return RedirectResponse("/plan/nuevo", 303)   # el plan se arma ahí; sin_plan pasa a False al confirmar

def guardar_ajustes(request: Request, form, usuario, db, atleta_id):
    """Guardar los ajustes generales: nunca rehace el plan ni pide confirmación."""
    atleta, redir = resolver(db, usuario, atleta_id)
    if redir:
        return redir
    crudo = crudo_de(db, atleta)
    if crudo is None:
        return RedirectResponse("/bienvenida" if primer_inicio.tiene_tubo(db, atleta) else "/ajustes", 303)
    pref = prefijo(usuario, atleta)
    valores = {k: form.get(k, "") for k in form.keys()}
    try:
        nuevo = crudo_general(crudo, form)
        cambios_txt = diferencias(crudo, nuevo)
        if not cambios_txt:
            return RedirectResponse(f"{pref}/ajustes?ok=sin", 303)
    except (ConfigError, ValueError) as ex:
        msg = texto(ex, request.state.t)
        campo = ex.campo if hasattr(ex, "clave") else campo_del_error(str(ex))
        extra = {"errores": {campo: msg}} if campo else {"error": msg}
        return render(request, "ajustes.html", status=400, **contexto_ajustes(db, atleta, usuario, crudo, {**valores_form(crudo, atleta), **valores},
                      **garmin_extra(request, db, usuario, atleta), **extra))
    cambios.aplicar_cambio(db, atleta, usuario, cambios.via_de(usuario, atleta), "Ajustes: cambió " + ", ".join(cambios_txt), {"ajustes": nuevo})
    if (nuevo.get("perfil") or {}).get("sensor") in SENSORES and atleta.sensor != nuevo["perfil"]["sensor"]:
        atleta.sensor = nuevo["perfil"]["sensor"]   # copia de consulta rápida; la verdad está en los ajustes
        db.commit()
    return RedirectResponse(f"{pref}/ajustes?ok=1", 303)

@router.post("/ajustes")
def ajustes_post(request: Request, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    return guardar_ajustes(request, form, usuario, db, None)

@router.post("/a/{atleta_id}/ajustes")
def ajustes_post_atleta(request: Request, atleta_id: int, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    return guardar_ajustes(request, form, usuario, db, atleta_id)

# ---------- historial ----------
def fila_historial(db, c, zona, crudo, hoy, snaps, pendientes, idioma="es"):
    base = cambios.puede_deshacer_base(c, crudo, hoy)
    orden = cambios.orden_ok(c, snaps)
    return {"c": c, "quien": cambios.autor_texto(db, c, idioma), "cuando": hora.local(c.fecha, zona).strftime("%d/%m/%Y %H:%M"),
            "puede": base and orden, "espera_deshacer": base and not orden, "via": c.via,
            "pendiente": cambios.es_pendiente(c), "puede_aceptar": cambios.puede_aceptar(c, pendientes),
            "resumen": cambios.resumen(c, tope=None), "lineas_nota": len((c.nota or "").splitlines())}

def pantalla_historial(request, usuario, db, atleta_id, **extra):
    atleta, redir = resolver(db, usuario, atleta_id)
    if redir:
        return redir
    crudo = crudo_de(db, atleta) or {}
    zona = hora.zona_de(crudo)
    hoy = hora.hoy_de(request.app.state.reloj, crudo)
    snaps, pendientes = cambios.instantanea(db, atleta.id, cambios.CAMPOS), cambios.pendientes_de(db, atleta.id)
    filas = [fila_historial(db, c, zona, crudo, hoy, snaps, pendientes, request.state.idioma) for c in cambios.historial(db, atleta.id)]
    return render(request, "historial.html", atleta=atleta, pref=prefijo(usuario, atleta), filas=filas,
                  es_atleta=usuario.id == atleta.id, **extra)

@router.get("/historial")
def historial_get(request: Request, usuario=Depends(actual), db=Depends(get_db)):
    return pantalla_historial(request, usuario, db, None, ok=request.query_params.get("ok"))

@router.get("/a/{atleta_id}/historial")
def historial_get_atleta(request: Request, atleta_id: int, usuario=Depends(actual), db=Depends(get_db)):
    return pantalla_historial(request, usuario, db, atleta_id, ok=request.query_params.get("ok"))

def historial_accion(request: Request, form, usuario, db, atleta_id, accion: str, cambio_id: int | None = None):   # accion: visto | deshacer
    atleta, redir = resolver(db, usuario, atleta_id)
    if redir:
        return redir
    pref = prefijo(usuario, atleta)
    if accion == "visto":
        if usuario.id != atleta.id:   # el coach no consume los avisos del atleta
            return RedirectResponse(f"{pref}/historial?ok=visto", 303)
        if cambio_id is None:
            cambios.marcar_vistos(db, atleta.id)
        elif not cambios.aceptar(db, atleta.id, cambio_id):
            return RedirectResponse(f"{pref}/historial?ok=orden_visto#c{cambio_id}", 303)
        return RedirectResponse(f"{pref}/historial?ok=visto", 303)
    try:
        cambios.deshacer(db, usuario, cambio_id, hoy=hora.hoy_de(request.app.state.reloj, crudo_de(db, atleta)))
    except cambios.SinPermiso:
        raise HTTPException(404) from None
    except cambios.NoSeDeshace as ex:
        return pantalla_historial(request, usuario, db, atleta_id, error=texto(ex, request.state.t))
    return RedirectResponse(f"{pref}/historial?ok=deshecho", 303)

@router.post("/historial/visto")
def historial_visto(request: Request, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    return historial_accion(request, form, usuario, db, None, "visto")

@router.post("/historial/{cambio_id}/visto")
def historial_visto_uno(request: Request, cambio_id: int, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    return historial_accion(request, form, usuario, db, None, "visto", cambio_id)

@router.post("/a/{atleta_id}/historial/{cambio_id}/visto")
def historial_visto_uno_atleta(request: Request, atleta_id: int, cambio_id: int, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    return historial_accion(request, form, usuario, db, atleta_id, "visto", cambio_id)

@router.post("/historial/{cambio_id}/deshacer")
def historial_deshacer(request: Request, cambio_id: int, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    return historial_accion(request, form, usuario, db, None, "deshacer", cambio_id)

@router.post("/a/{atleta_id}/historial/visto")
def historial_visto_atleta(request: Request, atleta_id: int, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    return historial_accion(request, form, usuario, db, atleta_id, "visto")

@router.post("/a/{atleta_id}/historial/{cambio_id}/deshacer")
def historial_deshacer_atleta(request: Request, atleta_id: int, cambio_id: int, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    return historial_accion(request, form, usuario, db, atleta_id, "deshacer", cambio_id)



# Claves y rangos de lo que `inbody_lectura.extraer_campos` saca de un Excel o PDF suelto (el formulario sale de `cuerpo_forma`).
CAMPOS_CUERPO = [("peso_kg", "Peso (kg)", True, 20, 400), ("pgc", "Grasa corporal (%)", True, 1, 70),
                 ("mme_kg", "Masa muscular esquelética (kg)", True, 5, 120), ("masa_grasa_kg", "Masa grasa (kg)", False, 1, 250),
                 ("grasa_visceral", "Grasa visceral (nivel)", False, 0, 40), ("puntuacion", "Puntuación InBody", False, 0, 120),
                 ("imc", "IMC", False, 8, 70)]
CAMPOS_EXTRA = [("agua_l", "Agua corporal total (L)", False, 10, 120), ("tmb_kcal", "Tasa metabólica basal (kcal)", False, 800, 4000),
                ("altura_cm", "Estatura (cm)", False, 120, 230)]
TODOS_CAMPOS = CAMPOS_CUERPO + CAMPOS_EXTRA
ENTEROS = ("grasa_visceral", "puntuacion", "altura_cm", "tmb_kcal")


def fecha_legible(request, iso: str) -> str:
    """«20 nov 2026» / «Nov 20, 2026» (como la fecha de un sello de Tu viaje); lo que no es una fecha, tal cual."""
    return fecha_texto(request, iso)


def _por_fecha(meds, fecha):
    return next((x for x in meds if x["fecha"] == fecha), None)


def _cargar(db, atleta):
    return cambios.instantanea(db, atleta.id, ("inbody",))["inbody"]


def ctx(db, usuario, atleta, **extra):
    return {"atleta": atleta, "pref": prefijo(usuario, atleta), **extra}


def ctx_form(db, usuario, atleta, med, origen, orig=None, **extra):
    """Lo que pinta `cuerpo_form.html`: `med` ya plano (`cuerpo_forma.valores_form`), los campos por sección y las
    básculas que se sugieren."""
    return ctx(db, usuario, atleta, med=med, origen=origen, editando=bool(orig), orig=orig, grupos=cf.campos(),
               mas_abierto=cf.hay_mas(med), basculas=cf.sugerencias(_cargar(db, atleta)), **extra)


def _count_param(request, name: str) -> int | None:
    value = request.query_params.get(name) or ""
    return int(value) if value.isascii() and value.isdigit() and len(value) <= 4 else None


def lista(request, usuario, db, atleta_id):
    atleta, redir = resolver(db, usuario, atleta_id)
    if redir:
        return redir
    meds = sorted(_cargar(db, atleta), key=lambda x: x["fecha"], reverse=True)
    completas = lambda x: all(x.get(k) is not None for k in ("peso_kg", "mme_kg", "pgc"))  # noqa: E731
    return render(request, "cuerpo.html", meds=meds, completas=completas, ok=request.query_params.get("ok"),
                  importadas=_count_param(request, "n"), **ctx(db, usuario, atleta))


def formulario_get(request, usuario, db, atleta_id, fecha=None):
    atleta, redir = resolver(db, usuario, atleta_id)
    if redir:
        return redir
    previa = None
    if fecha:
        previa = _por_fecha(_cargar(db, atleta), fecha)
        if previa is None:
            raise HTTPException(404)
    med = cf.valores_form(previa) if previa else {"fecha": date.today().isoformat()}
    return render(request, "cuerpo_form.html", error=None,
                  **ctx_form(db, usuario, atleta, med, cf.origen_de((previa or {}).get("origen")), fecha))


def _form_de_error(request, form, db, usuario, atleta, orig, status=200, **extra):
    """Vuelve a pintar el formulario con lo escrito (sin guardar)."""
    med = {k: v for k, v in form.items() if k not in ("csrf", "confirmado", "sobrescribir", "accion") and isinstance(v, str)}
    return render(request, "cuerpo_form.html", status=status,
                  **ctx_form(db, usuario, atleta, med, cf.origen_de(form.get("origen")), orig), **extra)


def guardar(request, form, usuario, db, atleta_id, fecha=None):
    atleta, redir = resolver(db, usuario, atleta_id)
    if redir:
        return redir
    t = request.state.t
    meds = _cargar(db, atleta)
    previa = _por_fecha(meds, fecha) if fecha else None
    if fecha and previa is None:
        raise HTTPException(404)
    orig = fecha
    existente = None
    try:
        if fecha is None:
            # Nueva con una fecha que ya existe: no escribe sin confirmar; al reemplazar conserva lo que el formulario no maneja.
            existente = _por_fecha(meds, str(form.get("fecha", "")).strip())
            previa = existente
        med = cf.medicion_desde_form(form, previa, exige_bascula=True)
        if fecha and med["fecha"] != fecha and any(x["fecha"] == med["fecha"] for x in meds):
            raise ErrorT("err.fecha_dup")
    except ConfigError as ex:
        return _form_de_error(request, form, db, usuario, atleta, orig, 400, error=texto(ex, t))
    if existente is not None:
        if form.get("confirmado") != "1":
            guardado, nuevo = cf.origen_de(existente.get("origen")), med["origen"]
            peor = cf.rango_origen(guardado) > cf.rango_origen(nuevo)
            ocultos = [(k, v) for k, v in form.items() if k not in ("csrf", "confirmado", "sobrescribir", "accion") and isinstance(v, str)]
            return render(request, "cuerpo_confirmar.html", fecha=fecha_legible(request, med["fecha"]), ocultos=ocultos, peor=peor, guardado=guardado,
                          nuevo=nuevo, **ctx(db, usuario, atleta))
        if form.get("sobrescribir") != "si":
            return _form_de_error(request, form, db, usuario, atleta, orig)
        fecha = existente["fecha"]
    nuevas = cf.agregar([x for x in meds if x["fecha"] != fecha], med)   # una gemela (día y año cruzados) no queda aparte
    verbo = "Editó" if fecha else "Agregó"
    cambios.aplicar_cambio(db, atleta, usuario, cambios.via_de(usuario, atleta),
                           f"{verbo} la medición InBody del {med['fecha']} (peso {med['peso_kg']} kg)", {"inbody": nuevas})
    return RedirectResponse(f"{prefijo(usuario, atleta)}/cuerpo?ok=1", 303)

MAX_HOJA_BYTES = 8 * 1024 * 1024


def _con_formato(campos: dict, tipo: str, desconocidos) -> dict:
    """Los campos leídos, con `_formato` si la hoja trae datos que el catálogo no conoce (solo sus nombres)."""
    if not desconocidos:
        return campos
    return {**campos, "_formato": {"tipo": tipo, "modelo": campos.get("bascula"), "desconocidos": desconocidos}}


def _has_values(fields: dict) -> bool:
    """True if a reading brings at least one measured value (a date, an hour or the scale alone do not count)."""
    return any(k not in cf.META and not k.startswith("_") and k != "historial" for k in fields)


def _skipped_text(t, plan: dict) -> str:
    """«N de M mediciones no se pueden usar (why: how many…)» for a file whose rows do not reach the preview."""
    reasons = Counter(row["motivo"] for row in plan["filas"] if row["motivo"])
    detail = "; ".join(f"{t('cimp.m_' + reason)}: {n}" for reason, n in reasons.items())
    return t("cuerpo.subir_omitidas", n=plan["omitidas"], total=len(plan["filas"]), detalle=detail)


def _leer_hoja(request, db, atleta, archivo) -> tuple[dict, str | None, list]:
    """Lee la hoja subida (nunca se guarda). Devuelve (campos, clave i18n del aviso o None). Sin Haiku si hay peso de Excel/PDF.
    Los campos traen `origen`: csv (CSV/Excel) o foto (PDF/imagen). La lectura puede traer `bascula` (etiqueta) y, si hay datos
    que el catálogo no conoce, `_formato` {tipo, modelo, desconocidos: [nombres]}.
    El tercer valor son todas las filas de un CSV/Excel de tabla (G4); [] en lo demás."""
    from . import inbody_haiku, inbody_lectura as il
    datos = archivo.file.read(MAX_HOJA_BYTES + 1) if archivo is not None and getattr(archivo, "filename", "") else b""
    if not datos:
        return {}, "cuerpo.subir_sin_archivo", []
    if len(datos) > MAX_HOJA_BYTES:
        return {}, "cuerpo.subir_grande", []
    tipo = il.detectar_tipo(datos)
    if tipo is None:
        return {}, "cuerpo.subir_formato", []
    origen = "csv" if tipo in ("xlsx", "csv") else "foto"
    campos: dict = {}
    filas: list = []
    if tipo == "xlsx":
        filas = il.mediciones_excel(datos)
        campos = il.la_mas_nueva(filas) or il.extraer_excel(datos)
    elif tipo == "csv":
        filas = il.mediciones_csv(datos)
        campos = il.la_mas_nueva(filas)
    elif tipo == "pdf":
        campos = il.extraer_campos(il.leer_pdf(datos))
    if tipo in ("xlsx", "csv"):
        campos = _con_formato(campos, "excel" if tipo == "xlsx" else "csv",
                              il.desconocidos_excel(datos) if tipo == "xlsx" else il.desconocidos_csv(datos))
    if campos.get("peso_kg") is not None:
        return {**campos, "origen": origen}, None, filas
    if tipo in ("xlsx", "csv"):   # Haiku solo lee fotos y PDF: no gasta una lectura del tope
        # sin peso en la más nueva: las demás filas pueden servir, así que viajan igual
        return ({**campos, "origen": origen}, None, filas) if _has_values(campos) or filas else (campos, "cuerpo.subir_tabla", [])
    s = request.app.state.settings
    if not s.anthropic_api_key:
        return campos, "cuerpo.subir_sin_ia", []
    if inbody_haiku.lecturas_del_mes(db, atleta.id) >= inbody_haiku.LECTURAS_HAIKU_MES:
        return campos, "cuerpo.subir_tope", []
    if inbody_haiku.lecturas_del_dia(db) >= inbody_haiku.LECTURAS_HAIKU_DIA_GLOBAL:
        return campos, "cuerpo.subir_tope_dia", []
    lectura_id = inbody_haiku.registrar_lectura(db, atleta.id).id   # counted before the call: parallel uploads cannot all slip under the cap
    db.commit()   # suelta la conexión antes de la llamada de red
    leido = inbody_haiku.leer_imagen(s, datos, tipo)
    if leido.pop("_fallo", False):   # no gasta una lectura del tope: la persona va a volver a intentar
        db.execute(inbody_haiku.LecturaInbody.__table__.delete().where(inbody_haiku.LecturaInbody.id == lectura_id))
        db.commit()
        return campos, "cuerpo.subir_fallo", []
    leido = _con_formato(leido, "foto", leido.pop("desconocidos", None))
    return ({**leido, "origen": "foto"} if leido else campos), None, []


def _filas_con_historial(campos: dict) -> list[dict]:
    """Las filas de la vista previa de una hoja con historial: la medición principal (completa) y las de la tabla (solo peso,
    músculo, % de grasa y razón AEC/ACT), todas de origen foto. Las del historial con la fecha de la principal se descartan;
    las que no traen los tres obligatorios se listan como «se omite». [] si ninguna fila del historial los trae."""
    hist = [f for f in campos.get("historial") or [] if isinstance(f, dict)]
    principal = {k: v for k, v in campos.items() if k not in ("historial", "origen") and not k.startswith("_")}
    filas = [{**f, "bascula": principal.get("bascula"), "origen": "foto"} for f in hist if f.get("fecha") != principal.get("fecha")]
    if not any(ci.fila_valida(f) for f in filas):
        return []
    return [*filas, {**principal, "origen": "foto"}] if principal.get("fecha") else filas


def _contado(t, r: dict) -> str:
    """«Se leyeron N datos…» y, si ya había medición, cuántos tenía, cuántos tendrá y cuáles cambian."""
    texto = t("cuerpo.leidos", n=r["leidos"])
    if r["antes"] is None:
        return texto
    texto += " " + t("cuerpo.leidos_antes", antes=r["antes"], despues=r["despues"], nuevos=r["nuevos"], cambian=len(r["cambian"]))
    if r["cambian"]:
        nombres = [t(f"ib.c.{k}") + ("" if tipo == "v" else " (%)" if tipo == "p" else " (" + t("cuerpo.leidos_rango") + ")")
                   for tipo, k in r["cambian"]]
        texto += " " + t("cuerpo.leidos_cambian", lista=", ".join(nombres[:8]) + ("…" if len(nombres) > 8 else ""))
    return texto


def subir(request, form, usuario, db, atleta_id):
    atleta, redir = resolver(db, usuario, atleta_id)
    if redir:
        return redir
    t = request.state.t
    meds = _cargar(db, atleta)
    orig = str(form.get("editar") or "").strip() or None   # editando: lo leído se pone sobre esa medición
    previa = _por_fecha(meds, orig) if orig else None
    if orig and previa is None:
        raise HTTPException(404)
    campos, clave, filas = _leer_hoja(request, db, atleta, form.get("archivo"))
    if clave in ("cuerpo.subir_sin_archivo", "cuerpo.subir_grande", "cuerpo.subir_formato"):
        return render(request, "cuerpo.html", status=400, error=t(clave), ok=None,
                      meds=sorted(meds, key=lambda x: x["fecha"], reverse=True),
                      completas=lambda x: all(x.get(k) is not None for k in ("peso_kg", "mme_kg", "pgc")), **ctx(db, usuario, atleta))
    pendiente, formato, skipped = None, campos.get("_formato"), ""
    if formato:   # datos que el catálogo no conoce: se anotan sus nombres (nunca valores) y se avisa al equipo, sin bloquear
        pendiente = formatos.registrar(db, atleta, formato["tipo"], formato["modelo"], formato["desconocidos"])
    if not orig and not filas and campos.get("historial"):   # hoja con historial (570): la principal + las de la tabla
        filas = _filas_con_historial(campos)
    if not orig and len(filas) > 1:   # varias mediciones: vista previa y confirmar (nada se guarda aún)
        plan = ci.preparar(filas, meds)
        if len(plan["lote"]) > 1:
            payload, firma = ci.firmar(request.app.state.settings.secret_key, atleta.id, filas)
            resp = render(request, "cuerpo_importar.html", plan=plan, payload=payload, firma=firma,
                          no_reconocida=bool(formato), **ctx(db, usuario, atleta))
            formatos.avisar(request.app, db, pendiente)
            return resp
        skipped = _skipped_text(t, plan) if plan["omitidas"] else ""
        validas = [f for f in filas if ci.fila_valida(f)]
        if len(plan["lote"]) == 1 and validas and not campos.get("historial"):   # una sola sirve: flujo de siempre con esa (no la más nueva a secas)
            from . import inbody_lectura as il
            campos = {**il.la_mas_nueva(validas), "origen": "csv"}
    leido = cf.leido_a_valores(campos)
    med = {**cf.valores_form(previa), **leido} if previa else leido   # lo leído pisa; lo demás se conserva
    fecha_leida = leido.get("fecha")
    if previa:
        med["fecha"] = orig   # el guardado usa la fecha del formulario
    else:
        med["fecha"] = fecha_leida or date.today().isoformat()
    origen = cf.origen_de(campos.get("origen"))
    failed = not _has_values(leido)
    if leido.get("peso_kg") is not None or (not failed and clave is None):
        guardada = previa or _por_fecha(meds, med["fecha"])   # editando se completa; como nueva con fecha repetida, se reemplaza
        aviso = _contado(t, cf.resumen_lectura(leido, cf.valores_form(guardada) if guardada else None, med))
        missing = [t(f"ib.c.{k}") for k in cf.OBLIGATORIOS if med.get(k) in (None, "")]
        if missing:
            aviso += " " + t("cuerpo.subir_faltan", lista=", ".join(missing))
        aviso += " " + t("cuerpo.subir_revisa")
        if previa and fecha_leida and fecha_leida != orig:
            aviso += " " + t("cuerpo.subir_otra_fecha", leida=fecha_leida, editada=orig)
        elif not previa and any(x["fecha"] == med["fecha"] for x in meds):
            aviso += " " + t("cuerpo.subir_reemplaza", fecha=fecha_legible(request, med["fecha"]))
    else:
        failed = True
        aviso = t(clave) if clave else t("cuerpo.subir_nada")
    if skipped:
        aviso += " " + skipped
    if formato:
        aviso += " " + t("cuerpo.subir_no_reconocida")
    resp = render(request, "cuerpo_form.html", error=None, aviso_hoja=aviso, hoja_fallo=failed,
                  **ctx_form(db, usuario, atleta, med, origen, orig))
    formatos.avisar(request.app, db, pendiente)
    return resp


def importar(request, form, usuario, db, atleta_id):
    """Confirma el lote de la vista previa: se revalida todo y se guarda en UN solo cambio (un deshacer)."""
    atleta, redir = resolver(db, usuario, atleta_id)
    if redir:
        return redir
    filas = ci.verificar(request.app.state.settings.secret_key, atleta.id, form.get("payload"), form.get("firma"))
    if filas is None:
        raise HTTPException(400, "Datos alterados")
    meds = _cargar(db, atleta)
    plan = ci.preparar(filas, meds, form.get("bascula"))
    if not plan["lote"]:
        raise HTTPException(400, "Nada que importar")
    if plan["falta_bascula"]:   # filas sin báscula y no escribieron una para el lote: otra vez la vista previa
        t = request.state.t
        return render(request, "cuerpo_importar.html", status=400, plan=plan, payload=form.get("payload"), firma=form.get("firma"),
                      error=t("err.obligatorio", nombre=t("cform.bascula")), **ctx(db, usuario, atleta))
    n, m = len(plan["lote"]), len(plan["reemplazan"])
    desc = f"Importó {n} mediciones InBody" + (f" ({m} reemplazadas)" if m else "")
    cambios.aplicar_cambio(db, atleta, usuario, cambios.via_de(usuario, atleta), desc, {"inbody": ci.fusionar(meds, plan["lote"])})
    return RedirectResponse(f"{prefijo(usuario, atleta)}/cuerpo?ok=importadas&n={n}", 303)


def borrar(request, form, usuario, db, atleta_id, fecha):
    atleta, redir = resolver(db, usuario, atleta_id)
    if redir:
        return redir
    meds = _cargar(db, atleta)
    if not any(x["fecha"] == fecha for x in meds):
        raise HTTPException(404)
    cambios.aplicar_cambio(db, atleta, usuario, cambios.via_de(usuario, atleta),
                           f"Borró la medición InBody del {fecha}", {"inbody": [x for x in meds if x["fecha"] != fecha]})
    return RedirectResponse(f"{prefijo(usuario, atleta)}/cuerpo?ok=borrada", 303)


def cuerpo_lista(request: Request, atleta_id: int | None = None, usuario=Depends(actual), db=Depends(get_db)):
    return lista(request, usuario, db, atleta_id)


def cuerpo_nuevo(request: Request, atleta_id: int | None = None, usuario=Depends(actual), db=Depends(get_db)):
    return formulario_get(request, usuario, db, atleta_id)


def cuerpo_nuevo_post(request: Request, atleta_id: int | None = None, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    return guardar(request, form, usuario, db, atleta_id)


def cuerpo_subir_post(request: Request, atleta_id: int | None = None, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    return subir(request, form, usuario, db, atleta_id)


def cuerpo_importar_post(request: Request, atleta_id: int | None = None, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    return importar(request, form, usuario, db, atleta_id)


def cuerpo_editar(request: Request, fecha: str, atleta_id: int | None = None, usuario=Depends(actual), db=Depends(get_db)):
    return formulario_get(request, usuario, db, atleta_id, fecha)


def cuerpo_editar_post(request: Request, fecha: str, atleta_id: int | None = None, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    return guardar(request, form, usuario, db, atleta_id, fecha)


def cuerpo_borrar(request: Request, fecha: str, atleta_id: int | None = None, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    return borrar(request, form, usuario, db, atleta_id, fecha)


for base in ("", "/a/{atleta_id}"):
    router.get(f"{base}/cuerpo")(cuerpo_lista)
    router.get(f"{base}/cuerpo/nuevo")(cuerpo_nuevo)
    router.post(f"{base}/cuerpo/nuevo")(cuerpo_nuevo_post)
    router.post(f"{base}/cuerpo/subir")(cuerpo_subir_post)
    router.post(f"{base}/cuerpo/importar")(cuerpo_importar_post)
    router.get(base + "/cuerpo/{fecha}/editar")(cuerpo_editar)
    router.post(base + "/cuerpo/{fecha}/editar")(cuerpo_editar_post)
    router.post(base + "/cuerpo/{fecha}/borrar")(cuerpo_borrar)
