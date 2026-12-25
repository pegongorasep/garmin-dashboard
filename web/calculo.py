"""Arma el `data.json` de una persona con el motor (dashboard/build.py) a partir de lo guardado en la base."""
import hashlib
import json
import logging
import os
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from dashboard import build, unidades
from dashboard.construir import cargar
from dashboard.metricas import noches, semana as mt_semana
from dashboard import i18n
from dashboard import validar
from dashboard.ajustes import normalizar_config
from dashboard.fechas import ZONA_DEFAULT
from viaje import orden

from . import pendientes as pendientes_hoy
from . import cambios, datos, hora, logros, manual, mientras, plan_vivo, premios, primer_inicio, tube_farewell, tubo, viaje_estado, viaje_grupo, viaje_llegada, viajes_en_orden
from .modelos import ActividadManual, ActivityHeartRate, Ajustes, CacheData, ConexionFuente, DatoGarmin, InBody, MiembroGrupo, Noche, Plan, RestingHeartRate, Sello, Subida, Usuario, ahora

log = logging.getLogger("web.calculo")
MINUTOS_CACHE = 30


AJUSTES_URL = "/ajustes/inicio"   # the single Ajustes screen (profile, notifications, training, advanced)
ANOTAR_URL = "/actividad/nueva"   # «Anotar a mano»: the only always-there way in; the big buttons are gone (the right way is a watch or the phone)
INSTALAR_URL = "/instalar?ver=1"   # desde el ☰: la página sale aunque haya dicho «Ahora no»; el JS esconde la liga si ya está instalada o en compu


def menu_de(idioma: str = "es", modo: str = "completo") -> list[dict]:
    """Lo que pinta el JS junto al ?; el plan vive en la pestaña Plan."""
    if modo in ("viajes", "viajes_plan"):   # V6 de docs/historial/PLAN_VIAJES.md: «viajes_plan» = el mismo menú más «Hacer un plan para correr» (sin plan)
        claves = [("ajustes", AJUSTES_URL), ("notificaciones", "/notificaciones"), ("monito", "/#monito")]
        if modo == "viajes_plan":
            claves.append(("plan_nuevo", "/plan/nuevo"))
        claves += [("anotar", ANOTAR_URL), ("aprende", "/aprende"), ("instalar", INSTALAR_URL), ("salir", "/salir")]
    else:
        claves = (("ajustes", "/ajustes"), ("aprende", "/aprende"), ("instalar", INSTALAR_URL), ("salir", "/salir"))
    return [{"texto": i18n.t(f"web.menu.{k}", idioma), "url": u} for k, u in claves]


def ui_modo(usuario, idioma: str = "es", tiene_plan: bool = True) -> dict:
    """Lo que `sitio.data_de` agrega a `ui` (fuera de la caché) para la propia persona: letra y su ☰."""
    return {"menu": menu_de(idioma, "viajes" if tiene_plan else "viajes_plan"),
            "letra": usuario.letra if usuario.letra in ("grande", "muy_grande") else "normal"}


def menu_admin(idioma: str = "es") -> dict:
    """El bloque aparte del ☰ (ui.menu_admin); lo agrega `sitio.data_de` según quien mira, así que no entra a la caché."""
    return {"titulo": i18n.t("web.menu.solo_admin", idioma),
            "items": [{"texto": i18n.t(f"web.menu.{k}", idioma), "url": u} for k, u in (("admin", "/admin"), ("panel", "/admin/panel"), ("uso", "/admin/uso"), ("diseno", "/diseno"))]}


def con_diseno(menu: list[dict], idioma: str = "es") -> list[dict]:
    """El ☰ de quien tiene permiso de ver /diseno sin ser admin: la liga va antes de «Salir». Como `menu_admin`, fuera de la caché."""
    liga = {"texto": i18n.t("web.menu.diseno", idioma), "url": "/diseno"}
    corte = next((n for n, i in enumerate(menu) if i["url"] == "/salir"), len(menu))
    return [*menu[:corte], liga, *menu[corte:]]


def plan_acciones(idioma: str = "es") -> list[dict]:
    """Botones de la pestaña Plan (ui.plan_acciones): llevan a los formularios del plan vivo."""
    return [{"texto": i18n.t(f"web.accion.{k}", idioma), "url": u} for k, u in
            (("viaje", "/plan/acciones#viaje"), ("enfermo", "/plan/acciones#enfermo"), ("carrera", "/plan/acciones#carrera"))]


FC_MAX_URL = "/ajustes/fc-max"   # POST /aceptar y /rechazar: la sugerencia de FC máxima de Hoy (web/fc_perfil.py)
FC_INICIO_URL = "/fc/inicio?desde=entreno"   # the heart-rate question (web/fc_perfil.py), reached from the one-time card in Entreno
ZONAS_URL = "/ajustes/zonas"   # «Mis zonas»: a donde llevan los avisos y textos que hablan de zonas
APRENDE_URL = "/aprende"   # raíz de las ligas «¿Por qué?» (ui.porques); el coach usa la misma, sin prefijo
PLAN_URL = "/plan/acciones"   # la página del plan (ajustes en el camino, eventos, rehacer): botón «Ajustar mi plan»
MENU = menu_de("es")
PLAN_ACCIONES = plan_acciones("es")


class SinConfig(Exception):
    """La persona todavía no tiene ajustes (no terminó el onboarding)."""


class DataInvalido(Exception):
    """El data.json calculado no pasó la lista blanca: no se sirve."""


def acciones_url(usuario: Usuario) -> str | None:
    return f"https://github.com/{usuario.repo}/actions/workflows/deploy.yml" if usuario.repo else None


_CARGAR = object()   # «lee los ajustes de la base» (None sí vale: la persona no tiene)


def config_de(db: Session, usuario: Usuario, menu: list | None = None, idioma: str | None = None, crudo_nuevo: dict | None = None,
              aj=_CARGAR) -> dict:
    """Config de la persona; `crudo_nuevo` (una propuesta) sustituye a los ajustes guardados. `aj`: sus `Ajustes` ya leídos (o None)."""
    if aj is _CARGAR:
        aj = db.get(Ajustes, usuario.id)
    idioma = idioma or usuario.idioma or "es"
    # sin ajustes (nadie los tiene al registrarse): el motor usa los de fábrica y la persona queda sin plan, con o sin copia
    base = crudo_nuevo if crudo_nuevo is not None else aj.config if aj else {"perfil": {"zona_horaria": ZONA_DEFAULT, "fc_max": 190}, "corrida": {"inicio": "2026-01-05"}}   # los de fábrica (config_por_defecto)
    crudo = {**base, "menu": menu_de(idioma) if menu is None else menu,
             "plan_acciones": plan_acciones(idioma), "idioma": idioma}
    crudo["unidades"] = unidades.normalize(usuario.unidades)   # km | mi: lo de la cuenta manda sobre el config
    crudo["zonas_url"] = ZONAS_URL
    crudo["fc_max_url"] = FC_MAX_URL
    crudo["fc_inicio_url"] = FC_INICIO_URL
    crudo["aprende_url"] = APRENDE_URL
    if aj is not None and not usuario.sin_plan:
        crudo["plan_url"] = PLAN_URL
    crudo["cuerpo_nuevo"] = "/cuerpo/nuevo"   # botón «Agregar medición» en Progreso > Cuerpo
    if not (crudo.get("perfil") or {}).get("sensor"):   # el sensor vive en los ajustes; el onboarding lo dejó en el usuario
        crudo["perfil"] = {**(crudo.get("perfil") or {}), "sensor": usuario.sensor or "banda"}
    if acciones_url(usuario):
        crudo["acciones_url"] = acciones_url(usuario)
    crudo["sin_plan"] = bool(usuario.sin_plan) or aj is None
    return normalizar_config(crudo)


def editar_urls(plan: dict) -> dict:
    """{"<n>/<id>": url} de las sesiones que el editor acepta (el que ve su data.json puede editar: puede_editar == puede_ver)."""
    return {f"{w['n']}/{s['id']}": f"/plan/sesion/{w['n']}/{s['id']}"
            for w in plan.get("weeks", []) for s in w.get("sessions", []) if s.get("tipo") in plan_vivo.TIPOS_EDITABLES}


def inbody_de(db: Session, usuario_id: int, crudo: dict) -> dict | None:
    filas = list(db.scalars(select(InBody).where(InBody.usuario_id == usuario_id).order_by(InBody.fecha)))
    # el motor necesita peso, músculo y % de grasa: una medición que solo trae el peso se guarda pero aún no se muestra
    filas = [f for f in filas if all(f.valores.get(k) is not None for k in ("peso_kg", "mme_kg", "pgc"))]
    if not filas:
        return None
    # `prime` (la mejor medición) puede guardarse en los ajustes crudos; si no, el motor toma la de menor % de grasa
    return {"nota": crudo.get("inbody_nota"), "prime": crudo.get("inbody_prime"),
            "mediciones": [f.valores for f in filas]}


def datos_de(db: Session, usuario: Usuario, crudo: dict | None = None) -> dict:
    """El mismo dict que `build.load_data`, desde `datos_garmin` + `inbody`."""
    d = datos.leer_archivos(db, usuario.id)
    a_mano = manual.de_persona(db, usuario.id)
    if a_mano:   # a mano: entran con la forma de Garmin (sin la nota); el esfuerzo va como `rpe` en sus detalles
        d["activities"] = sorted([*d["activities"], *(manual.a_actividad(f) for f in a_mano)],
                                 key=lambda a: (a.get("startTimeLocal") or "", str(a.get("id") or "")), reverse=True)
        d["details"] = {**d["details"], **{f"m{f.id}": x for f in a_mano if (x := manual.detalle_de(f))}}
        muestras = dict(db.execute(select(ActivityHeartRate.actividad_id, ActivityHeartRate.samples)
                                   .where(ActivityHeartRate.actividad_id.in_([f.id for f in a_mano]))).all())
        for f in a_mano:   # phone heart-rate samples feed the zone minutes like the Garmin `serie`; never leave in data.json
            if muestras.get(f.id):
                d["details"][f"m{f.id}"] = {**d["details"].get(f"m{f.id}", {}), "fc_muestras": muestras[f.id]}
    # resting heart rate from a phone source, in the shape of Garmin's daily summaries (the motor averages the last 7 days)
    reposo = db.execute(select(RestingHeartRate.fecha, RestingHeartRate.bpm).where(RestingHeartRate.usuario_id == usuario.id)
                        .order_by(RestingHeartRate.fecha.desc()).limit(NIGHTS_KEPT)).all()
    d["resting_phone"] = [{"calendarDate": f.isoformat(), "heartRate": {"restingValue": b}} for f, b in reposo]
    _add_nights(db, usuario.id, d)
    d["inbody"] = inbody_de(db, usuario.id, crudo if crudo is not None else (db.get(Ajustes, usuario.id).config))
    return d


NIGHTS_KEPT = 400   # more than the sleep card shows (365 days) plus the nights its ranges need
RANGE_DAYS = 28   # the HRV range compares a night with the nights of the 28 days before it


def _add_nights(db: Session, user_id: int, d: dict) -> None:
    """Sleep and HRV from the phone, in the shape of Garmin's; a date that already has Garmin data keeps Garmin's.

    `phone_sleep` / `phone_hrv` keep every phone night apart: the day light is decided only with them."""
    rows = db.execute(select(Noche.fecha, Noche.dormido_s, Noche.vfc_ms, Noche.vfc_tipo, Noche.profundo_s, Noche.ligero_s,
                             Noche.rem_s, Noche.despierto_s).where(Noche.usuario_id == user_id)
                      .order_by(Noche.fecha.desc()).limit(NIGHTS_KEPT)).all()[::-1]
    sleep, hrv = [], []
    if not rows and db.scalar(select(func.count(ConexionFuente.id))
                              .where(ConexionFuente.usuario_id == user_id, ConexionFuente.revoked_at.is_(None))):
        d["no_phone_nights"] = True   # the card asks for the sleep permission
    for i, (day, seconds, value, kind, deep, light, rem, awake) in enumerate(rows):
        if seconds is not None:
            sleep.append({"calendarDate": day.isoformat(), "sleepTimeSeconds": seconds, "deepSleepSeconds": deep,
                          "lightSleepSeconds": light, "remSleepSeconds": rem, "awakeSleepSeconds": awake,
                          "phone_stages": True})
        if value is None:
            continue
        since = day - timedelta(days=RANGE_DAYS)
        entry = {"calendarDate": day.isoformat(), "lastNightAvg": value, "phone_kind": kind or "phone"}
        baseline = noches.hrv_range([v for f, _, v, k, *_ in rows[:i] if f >= since and k == kind])
        if baseline:
            entry["baseline"] = baseline
        hrv.append(entry)
    d["phone_sleep"], d["phone_hrv"] = sleep, hrv
    for key, field, extra in (("sleep", "sleepTimeSeconds", sleep), ("hrv", "lastNightAvg", hrv)):
        if extra:
            taken = {x.get("calendarDate") for x in d[key] if x.get(field) is not None}
            added = [x for x in extra if x["calendarDate"] not in taken]
            replaced = {x["calendarDate"] for x in added}
            d[key] = [x for x in d[key] if x.get("calendarDate") not in replaced] + added


def plan_de(db: Session, usuario: Usuario) -> dict:
    p = db.get(Plan, usuario.id)
    return p.plan if p else cargar.load(build.ROOT / "plan" / "plan.example.json")


def _huella_codigo(raiz=None) -> str:
    """Huella del código del motor: si cambia (un deploy), el data.json guardado en caché deja de valer. Incluye las subcarpetas
    (`dashboard/metricas/`, `dashboard/construir/`) con su ruta relativa en el hash."""
    raiz = raiz or build.ROOT
    h = hashlib.sha256()
    for carpeta in ("dashboard", "plan", "i18n"):
        for f in sorted((raiz / carpeta).rglob("*")):
            if f.is_file() and f.suffix in (".py", ".csv", ".yaml", ".json"):
                h.update(f.relative_to(raiz).as_posix().encode() + f.read_bytes())
    return h.hexdigest()[:16]


CODIGO = _huella_codigo()


def huella(db: Session, usuario: Usuario, hoy_local: str, idioma: str = "es", aj=_CARGAR) -> str:
    """Hash de todo lo que hace cambiar el `data.json`: una sola consulta (subconsultas escalares; sin traer el JSON del plan). `aj`: los
    ajustes con los que se va a calcular; así, si alguien los cambia justo ahora, lo calculado no queda guardado con la huella nueva."""
    if aj is _CARGAR:
        aj = db.get(Ajustes, usuario.id)
    n, ultimo, man_n, man_ult, ib_n, ib_ult, pl_v, pl_act, subida, reposo_sig, night_n, night_last, health_n = db.execute(select(
        select(func.count(DatoGarmin.id)).where(DatoGarmin.usuario_id == usuario.id).scalar_subquery(),
        select(func.max(DatoGarmin.actualizado)).where(DatoGarmin.usuario_id == usuario.id).scalar_subquery(),
        select(func.count(ActividadManual.id)).where(ActividadManual.usuario_id == usuario.id).scalar_subquery(),
        select(func.max(ActividadManual.actualizada)).where(ActividadManual.usuario_id == usuario.id).scalar_subquery(),
        select(func.count(InBody.id)).where(InBody.usuario_id == usuario.id).scalar_subquery(),
        select(func.max(InBody.actualizado)).where(InBody.usuario_id == usuario.id).scalar_subquery(),
        select(Plan.version).where(Plan.usuario_id == usuario.id).scalar_subquery(),
        select(Plan.actualizado).where(Plan.usuario_id == usuario.id).scalar_subquery(),
        select(func.max(Subida.fecha)).where(Subida.usuario_id == usuario.id, Subida.ok.is_(True)).scalar_subquery(),
        select(func.coalesce(func.sum(RestingHeartRate.bpm * 1000 + 1), 0)).where(RestingHeartRate.usuario_id == usuario.id)
        .scalar_subquery(),
        select(func.count(Noche.id)).where(Noche.usuario_id == usuario.id).scalar_subquery(),
        select(func.max(Noche.actualizado)).where(Noche.usuario_id == usuario.id).scalar_subquery(),
        select(func.count(ConexionFuente.id)).where(ConexionFuente.usuario_id == usuario.id, ConexionFuente.revoked_at.is_(None))
        .scalar_subquery())).one()
    partes = [hoy_local, idioma, json.dumps([menu_de(idioma), plan_acciones(idioma), PLAN_URL]), n, str(ultimo), aj.version if aj else 0, str(aj.actualizado) if aj else "",
              pl_v or 0, str(pl_act) if pl_act else "", (str(ib_n), str(ib_ult)),
              usuario.repo, usuario.repo_id, usuario.historial_pendiente, str(subida), usuario.sensor, bool(usuario.sin_plan), unidades.normalize(usuario.unidades), CODIGO,
              (str(man_n), str(man_ult)), str(reposo_sig), (str(night_n), str(night_last)), health_n]   # reposo_sig: changes with any resting-HR row (count and values)
    return hashlib.sha256(json.dumps(partes, default=str).encode()).hexdigest()


HORAS_SIN_SUBIR = 24
LIGA_KEY = "https://connect.garmin.com/app/settings/personalApiToken"


def estado_repo(db: Session, usuario: Usuario, ahora_utc: datetime, idioma: str = "es") -> dict | None:
    """Aviso para quien tiene repo vinculado y lleva más de 24 h sin subir (o nunca ha subido). Nada si no está vinculado."""
    if not usuario.repo_id:
        return None
    ultima = tubo.ultima_subida(db, usuario.id)
    if ultima and ahora_utc - ultima < timedelta(hours=HORAS_SIN_SUBIR):
        return None
    cuando = (i18n.t("web.repo.nunca", idioma) if ultima is None else
              i18n.t("web.repo.hace", idioma, h=int((ahora_utc - ultima).total_seconds() // 3600)))
    return {"texto": i18n.t("web.repo.aviso", idioma, cuando=cuando),
            "ligas": [{"texto": i18n.t("web.repo.actions", idioma), "url": f"https://github.com/{usuario.repo}/actions"},
                      {"texto": i18n.t("web.repo.key", idioma), "url": LIGA_KEY}]}


PREFIJABLES = ("/ajustes", "/historial", "/cuerpo", "/plan")   # rutas que existen también bajo /a/<id>


def con_prefijo(salida: dict, pref: str) -> dict:
    """Cuando el coach ve a su atleta: las ligas de edición, el menú y los avisos llevan /a/<id>."""
    def f(url):
        return pref + url if isinstance(url, str) and url.startswith(PREFIJABLES) else url
    ui = salida["ui"]
    ui = {**ui, "menu": [{**m, "url": f(m["url"])} for m in ui.get("menu") or []],
          "plan_acciones": [{**a, "url": f(a["url"])} for a in ui.get("plan_acciones") or []],
          "plan_url": f(ui.get("plan_url")), "zonas_url": f(ui.get("zonas_url")), "fc_max_url": f(ui.get("fc_max_url")), "repetir_url": f(ui.get("repetir_url")),
          "propuesta_url": f(ui.get("propuesta_url")), "plan_nuevo_url": f(ui.get("plan_nuevo_url")), "retomar_url": f(ui.get("retomar_url")),
          "editar_urls": {k: f(v) for k, v in (ui.get("editar_urls") or {}).items()}}
    if ui.get("cuerpo_nuevo"):
        ui["cuerpo_nuevo"] = f(ui["cuerpo_nuevo"])
    out = {**salida, "ui": ui}
    if out.get("avisos"):
        out["avisos"] = [{**a, "url": f(a.get("url"))} for a in out["avisos"]]
    return out


def editar_manual(db: Session, usuario: Usuario, pref: str = "", editable: bool = True, filas: list | None = None) -> dict:
    """{"m<id>": ruta} para editar cada actividad a mano; vacío si quien mira no puede editar (un coach sin permiso). Sin la nota.
    `filas`: las actividades a mano ya leídas (`manual.de_persona`)."""
    if pref and not editable:
        return {}
    filas = manual.de_persona(db, usuario.id) if filas is None else filas
    return {f"m{f.id}": f"{pref}/actividad/{f.id}" for f in filas}


def contar_grupos(db: Session, usuario: Usuario, pref: str = "", grupos: list | None = None) -> int:
    """Cuántos grupos tiene la persona; 0 cuando un coach ve a su atleta (no se le muestra). `grupos`: sus ids ya leídos."""
    if pref:
        return 0
    if grupos is not None:
        return len(grupos)
    return db.scalar(select(func.count()).select_from(MiembroGrupo).where(MiembroGrupo.usuario_id == usuario.id)) or 0


def _ui_recordatorio(cfg: dict, ahora_naive: datetime, pref: str) -> dict:
    """`ui.recordatorio_corrida`: quien no tiene repo puede anotar su corrida de hoy a mano (fecha local de la persona)."""
    fecha = hora.local(ahora_naive, cfg["timezone"]).date().isoformat()
    return {"fecha": fecha, "url": f"{pref}/actividad/nueva?tipo=correr&fecha={fecha}"}


def _con_llegada(db: Session, uid: int, clave: str, hoy: date, idioma: str, tarjeta: dict) -> None:
    """Adds `llegada` (the new arrival of the person in `clave`, docs/PLAN_LLEGADA.md) to a Tu viaje card when there is one (a group card needs `mi_km`: 0 km contributed, nothing to celebrate). Never breaks the data.json."""
    if clave != "p" and not tarjeta.get("mi_km"):
        return   # a group arrival is celebrated only by who put km into that trip (the stamp stays in the passport)
    try:
        if (llegada := viaje_llegada.de(db, uid, clave, hoy, idioma)) is not None:
            tarjeta["llegada"] = llegada
    except Exception:   # noqa: BLE001 - the card works without it
        log.exception("ui.viaje.llegada de usuario %s", uid)
        db.rollback()


def _novedades(db: Session, uid: int, hoy: date, idioma: str, filas_premios: list,
               callado: tuple[set, set] = (frozenset(), frozenset())) -> list[dict]:
    """`ui.novedades`: what was won today or yesterday (prizes first, then garments) as `paso`-like items {cosa, titulo|nombre, dato, zona}, at most
    ONE (the most important): the phone celebrates it if it has not seen it; nothing older is ever replayed, not even on a new phone. Never breaks the data.json.
    `callado` = (prizes, places) from a group trip where the person put in 0 km (`premios.silenciados`): those are not celebrated."""
    try:
        premios_callados, lugares_callados = callado
        ganados = [x for x in premios.recientes(db, uid, hoy, idioma, filas=filas_premios)
                   if (x["zona"], x["cosa"].removeprefix(f"premio_{x['zona']}_")) not in premios_callados]
        return viaje_estado.la_mas_nueva([*ganados, *viaje_estado.cosas_nuevas(db, uid, hoy, idioma, callados=lugares_callados)])
    except Exception:   # noqa: BLE001 - the card works without it
        log.exception("ui.novedades de usuario %s", uid)
        db.rollback()
        return []


def _ui_viaje(db: Session, usuario: Usuario, salida: dict, base: dict, cfg: dict, hechos, n_grupos: int, ahora_naive: datetime) -> None:
    """`ui.viaje` and the lines around it, with every km text in the unit of the account."""
    with i18n.usar_unidad(unidades.normalize(cfg.get("unidades"))):
        _ui_viaje_en(db, usuario, salida, base, cfg, hechos, n_grupos, ahora_naive)


def _ui_viaje_en(db: Session, usuario: Usuario, salida: dict, base: dict, cfg: dict, hechos, n_grupos: int, ahora_naive: datetime) -> None:
    """Tu viaje en Hoy (`ui.entreno`, `ui.viaje`, `ui.viajes_grupo`, `ui.sencillo`, `ui.hoy_linea`); solo la propia persona. Nunca tumba el data.json."""
    salida["ui"]["entreno"] = primer_inicio.entreno(db, usuario, hechos.plan)   # ¿hay Entreno (la otra pestaña)? solo la propia persona
    salida["ui"]["entreno_plan"] = hechos.plan
    # fuera de la caché y solo de la propia persona; sin Hoy en modo inicial (`hechos.actividad`). Nunca tumba el data.json.
    hoy_viaje = hora.hoy_de(ahora_naive, cfg)
    pendientes: list = []   # the `paso`s of every card: `nuevo` is marked once, with one query (viaje_estado.marcar_nuevos)
    estado_viaje = viaje_estado.para_hoy(db, usuario, hoy_viaje, hechos.saltados, hechos.actividad, cfg["idioma"], pendientes)
    if estado_viaje is not None:
        if estado_viaje.get("estado") != "invitar":
            _con_llegada(db, usuario.id, "p", hoy_viaje, cfg["idioma"], estado_viaje)
        salida["ui"]["viaje"] = estado_viaje
        _viaje_en_tu_semana(db, usuario, salida, estado_viaje)
    if n_grupos:
        de_grupo = viaje_grupo.para_hoy(db, usuario, hoy_viaje, cfg["idioma"], pendientes)
        if de_grupo:
            for tarjeta in de_grupo:
                _con_llegada(db, usuario.id, f"g{tarjeta['grupo_id']}", hoy_viaje, cfg["idioma"], tarjeta)
            salida["ui"]["viajes_grupo"] = de_grupo
    try:   # a member who put in 0 km in a group's trip does not celebrate what THAT trip won (the stamp and places stay theirs)
        callado = premios.silenciados(db, usuario.id) if n_grupos else (set(), set())
    except Exception:   # noqa: BLE001
        db.rollback()
        callado = (set(), set())
    try:
        viaje_estado.marcar_nuevos(db, usuario.id, hoy_viaje, [p for p in pendientes if (p[1], p[2]) not in callado[1]])
    except Exception:   # noqa: BLE001 - the globito works without `nuevo`
        db.rollback()
    try:
        filas_premios = premios.todos(db, usuario.id)   # one read for `novedades` and `pendiente`
    except Exception:   # noqa: BLE001
        db.rollback()
        filas_premios = []
    salida["ui"]["novedades"] = _novedades(db, usuario.id, hoy_viaje, cfg["idioma"], filas_premios, callado)
    from . import viajes_orden   # el orden y estado de la pantalla única (reusa lo de arriba)
    salida["ui"]["sin_grupo"] = not n_grupos   # no group: Tu viaje shows the «create or join» card
    if not n_grupos:   # and, if they just left or were removed, it says so (docs/PLAN_NIVELES_RUTAS.md T4)
        try:
            from . import grupos   # here: `grupos` imports `grupos_resumen`, which imports this module
            if (salidas := grupos.salidas_de(db, usuario.id, cfg["idioma"])):
                salida["ui"]["salida_grupo"] = {"texto": salidas[0]}
        except Exception:   # noqa: BLE001 - the card works without it
            db.rollback()
    salida["ui"]["sencillo"] = viajes_orden.armar(db, usuario, hoy_viaje, estado_viaje, salida["ui"].get("viajes_grupo") or [], cfg["idioma"],
                                              unidades.normalize(cfg.get("unidades")))
    if (pendiente := pendientes_hoy.de(db, usuario, hoy_viaje, cfg["idioma"], estado_viaje, salida["ui"]["sencillo"], unidades.normalize(cfg.get("unidades")), filas_premios, callado[0])):
        salida["ui"]["pendiente"] = pendiente   # the one thing waiting on Hoy (web/pendientes.py)
    if hechos.plan:   # la línea de hoy de Viajes (V2); pura, nunca tumba el data.json
        try:
            linea = viajes_orden.linea_hoy(base, estado_viaje, salida["ui"].get("viajes_grupo") or [], cfg["idioma"])
        except Exception:   # noqa: BLE001 - Viajes no depende de esta línea
            log.exception("ui.hoy_linea de usuario %s", usuario.id)
            linea = None
        if linea:
            salida["ui"]["hoy_linea"] = linea


def _validar(salida: dict, uid: int) -> None:
    """Revisa la lista blanca del data.json; si algo no cumple, lo registra y truena con DataInvalido."""
    problemas = validar.problemas(salida)
    if problemas:
        log.error("data.json de usuario %s no cumple la lista blanca: %s", uid, problemas)
        raise DataInvalido(problemas)


def calcular(db: Session, usuario: Usuario, *, ahora_utc: datetime | None = None, pref: str = "", idioma: str | None = None,
             sync: dict | None = None, editable: bool = True, registrar: bool = False, viaje: bool = False) -> dict:
    """data.json de la persona (con el aviso de repo atrasado, que no se guarda en la caché porque depende de la hora).
    `registrar`: solo cuando la propia persona lo pide, anota sus logros nuevos (`logros.py`); `ui.logros` (contadores) va siempre.
    `viaje`: solo el `data.json` de la propia persona en el sitio (`ui.viaje` y `ui.viajes_grupo`, Tu viaje en Hoy); nunca coach, grupo
    ni MCP.
    Truena con SinConfig o DataInvalido."""
    # Todo lo que se reparte por la petición se lee una vez: los ajustes y la config (valores: la caché hace commit y expira los objetos),
    # las actividades a mano y lo que Hoy necesita de grupos, avisos y pasos (`primer_inicio.hechos_de`).
    aj = db.get(Ajustes, usuario.id)
    cfg = config_de(db, usuario, idioma=idioma, aj=aj)
    uid = usuario.id
    base = _calcular_cacheado(db, usuario, ahora_utc, idioma, aj=aj, cfg=cfg)
    conteo = logros.registrar(db, uid, base) if registrar else None
    ahora_naive = ahora_utc or ahora()
    leer_manual = not (pref and not editable)
    a_mano = manual.de_persona(db, uid) if leer_manual else []
    hechos = primer_inicio.hechos_de(db, usuario, a_mano, tiene_plan=not cfg["sin_plan"])
    # `grupos` también va fuera de la caché: la huella no cuenta las membresías. Al coach que ve a su atleta no se le muestra.
    n_grupos = contar_grupos(db, usuario, pref, hechos.grupos)
    # `coach`: solo cuando un coach ve a su atleta, con el mismo nombre que le muestra su página de atletas (nada más).
    coach = {"nombre": usuario.apodo or usuario.correo, "volver": "/coach"} if pref else None
    salida = {**base, "ui": {**base["ui"], "repo_estado": estado_repo(db, usuario, ahora_naive, base.get("idioma") or "es"),
                             "grupos": n_grupos, "coach": coach, "editar_manual": editar_manual(db, usuario, pref, editable, a_mano),
                             "actividades_url": f"{pref}/api/actividades",
                             "carrera_url": f"{pref}/actividad/carrera" if editable else None, "primer_inicio": primer_inicio.de(db, usuario, pref, editable, hechos),
                             "vacios": primer_inicio.vacios(db, usuario, base["ui"]["sin_plan"], pref, editable, hechos),
                             **({"sync": sync} if sync is not None and not pref else {})}}
    salida["ui"]["recordatorio_corrida"] = _ui_recordatorio(cfg, ahora_naive, pref) if editable and not usuario.repo_id else None
    if not pref:
        salida["ui"]["zona"] = cfg["timezone"]   # el JS la compara con la del teléfono (`POST /api/zona`); al coach no se le manda
    if viaje and not pref:
        _ui_viaje(db, usuario, salida, base, cfg, hechos, n_grupos, ahora_naive)
    salida["ui"]["logros"] = logros.resumen(db, uid, base, conteo=conteo)   # fuera de la caché: los contadores no quedan viejos
    salida["ui"].update(_ui_saltos(cfg, salida["ui"], ahora_naive, editable))
    hoy_local = hora.hoy_de(ahora_naive, cfg)
    pausa = _ui_pausa(plan_vivo.con_pausas(cfg, hoy_local), hoy_local, pref, editable, cfg["idioma"])
    if pausa is not None:   # absent (not None) without an open pause: the data.json of a person with no pause stays as before
        salida["ui"]["pausa"] = pausa
    regreso = _ui_regreso(plan_vivo.con_pausas(cfg, hoy_local), hoy_local, cfg["idioma"])
    if regreso is not None:   # absent too when there is nothing to say
        salida["ui"]["regreso"] = regreso
    # También fuera de la caché: se van al marcarlos vistos. El coach no los ve: son del atleta y siguen pendientes.
    avisos = [] if pref else cambios.avisos_de(db, uid, base.get("idioma") or "es")
    if avisos:
        salida["avisos"] = avisos
    if viaje and not pref:   # only the person's own data.json on the site
        _ui_mientras(db, uid, salida, hora.hoy_de(ahora_naive, cfg), cfg["idioma"], unidades.normalize(cfg.get("unidades")))
        _ui_mes(db, uid, salida, hora.hoy_de(ahora_naive, cfg))
        farewell = tube_farewell.reminder(db, usuario, ahora_naive, base.get("idioma") or "es")
        if farewell:
            salida["ui"]["tube_farewell"] = farewell
    if pref:
        salida["sleep_card"] = None   # sleep is the athlete's own card: a coach does not get it
        _hide_day_light(salida)
    _validar(salida, uid)
    return con_prefijo(salida, pref) if pref else salida


def _ui_mientras(db: Session, uid: int, salida: dict, hoy: date, idioma: str, unidad: str = "km") -> None:
    """`ui.mientras` («Mientras no estabas», web/mientras.py) and its «Ocultar» fingerprint in `ui.avisos`; absent when there is nothing to tell.
    `ui.avisos` comes from the shared cache: copied before adding."""
    tarjeta = mientras.de(db, uid, hoy, idioma, unidad)
    if tarjeta is None:
        return
    huella_ = tarjeta.pop("huella")
    salida["ui"]["mientras"] = tarjeta
    salida["ui"]["avisos"] = {**(salida["ui"].get("avisos") or {}), mientras.ID_AVISO: huella_}


def _ui_mes(db: Session, uid: int, salida: dict, hoy: date) -> None:
    """`hoy.tu_mes` («Tu febrero», from the shared cache, so copied) gets `llegadas`: the arrivals and stamps earned in that month, and its
    «Ocultar» fingerprint goes to `ui.avisos.mes` (one per month). Nothing without the card."""
    tarjeta = (salida.get("hoy") or {}).get("tu_mes")
    if not tarjeta:
        return
    try:
        ini = date.fromisoformat(tarjeta["mes"] + "-01")
        fin = (ini + timedelta(days=32)).replace(day=1) - timedelta(days=1)
        dia = func.coalesce(Sello.ultima, Sello.fecha)
        n = db.scalar(select(func.count()).select_from(Sello).where(Sello.usuario_id == uid, dia >= ini, dia <= fin, Sello.pais.notin_(viajes_en_orden.zonas_ocultas(db, uid)))) or 0   # an ordered trip only for who has the switch on
    except Exception:   # noqa: BLE001 - the recap works without the count
        log.exception("hoy.tu_mes.llegadas de usuario %s", uid)
        db.rollback()
        n = 0
    salida["hoy"] = {**salida["hoy"], "tu_mes": {**tarjeta, "llegadas": n}}
    salida["ui"]["avisos"] = {**(salida["ui"].get("avisos") or {}), "mes": hashlib.sha1(f"mes|{tarjeta['mes']}".encode()).hexdigest()[:16]}


def _hide_day_light(salida: dict) -> None:
    """A coach does not get the colour of the athlete's day light: it comes from their sleep."""
    if salida.get("hoy"):
        salida["hoy"] = {**salida["hoy"], "semaforo": {"color": "sin_datos", "fuera": 0, "repetir_semana": False}, "señales": []}
    weeks = [*(salida.get("semanas_hoy") or []), *(salida.get("semanas_libres") or []), salida.get("semana_libre") or {}, salida.get("semana") or {}]
    for week in weeks:
        for day in week.get("dias") or []:
            if "luz" in day:
                day["luz"] = None


def _viaje_en_tu_semana(db: Session, usuario: Usuario, salida: dict, estado_viaje: dict) -> None:
    """`hoy.tu_semana.viaje` {km, lugar}: los km que avanzó en Tu viaje esa semana y a dónde va (solo con la ruta en camino y km > 0: sin ruta activa, ya llegó o la dejó, no hay «rumbo a»).
    `hoy` viene de la caché compartida: se copia antes de tocarlo. Nunca tumba el data.json."""
    ts = (salida.get("hoy") or {}).get("tu_semana")
    if ts and estado_viaje.get("estado") == "llego":   # arrived and nobody chose yet (the auto-start has not happened): the Sunday notice says so
        salida["hoy"] = {**salida["hoy"], "tu_semana": {**ts, "viaje_espera": True}}
        return
    if not ts or estado_viaje.get("estado") != "en_camino":
        return
    try:
        km = viaje_estado.km_de_semana(db, usuario, date.fromisoformat(ts["inicio"]), date.fromisoformat(ts["fin"]))
        if km > 0:
            salida["hoy"] = {**salida["hoy"], "tu_semana": {**ts, "viaje": {"km": km, "lugar": estado_viaje["ruta"]}}}
    except Exception:   # noqa: BLE001 - Hoy no depende del viaje
        log.exception("hoy.tu_semana.viaje de usuario %s", usuario.id)
        db.rollback()


def calcular_base(db: Session, usuario: Usuario, ahora_utc: datetime | None = None, idioma: str | None = None) -> dict:
    """Solo lo común del data.json de la persona (la parte con caché): sin lo que `calcular` agrega a `ui` de la propia persona
    (primer inicio, vacíos, logros, avisos, menú, ligas de edición...). Para quien lee a otra persona (tarjetas, feed, perfil).
    Misma validación y mismas excepciones que `calcular` (SinConfig, DataInvalido); nunca registra logros. No se modifica.
    Si quien llama puso `db.info["memo_base"] = {}` (una petición que lee lo mismo de cada persona dos veces, como la página del grupo),
    la segunda lectura sale de ahí sin consultar la caché otra vez."""
    memo = db.info.get("memo_base")
    clave = (usuario.id, idioma)   # one request, one clock: callers that pass the app clock and callers that pass None share the read
    if memo is not None and clave in memo:
        return memo[clave]
    base = _calcular_cacheado(db, usuario, ahora_utc, idioma)
    problemas = validar.problemas(base)
    if problemas:
        log.error("data.json de usuario %s no cumple la lista blanca: %s", usuario.id, problemas)
        raise DataInvalido(problemas)
    if memo is not None:
        memo[clave] = base
    return base


def _ui_saltos(cfg: dict, ui: dict, ahora_naive: datetime, editable: bool) -> dict:
    """«Repetir semanas»: las ligas y lo que el diálogo ofrece (según la secuencia actual). Vacío sin semana en curso (sin plan,
    en pausa), o si quien mira no puede editar: lo que no aplica no sale. Va fuera de la caché: depende de hoy y de quién mira.
    - `repetir_esta`: {semana, sigue}: repetir la semana en curso (la próxima vuelve a ser la misma; `sigue` = la que viene después, o None).
    - `repetir_pasada`: {semana, sigue, desde, hasta} = la semana de plan de la semana real anterior (con una pausa en medio, la última
      con plan), solo si es menor que la actual (si no, ya se regresó); None si no aplica (semana 1, pausa, ya repetida).
    - `retomar_opciones`: las demás semanas anteriores, con las fechas de su última vuelta."""
    vacio = {"propuesta_url": None, "plan_nuevo_url": None, "retomar_url": None, "retomar_opciones": [],
             "repetir_esta": None, "repetir_pasada": None}
    if not editable or not ui.get("repetir_url"):
        return vacio
    hoy = hora.hoy_de(ahora_naive, cfg)
    cfg = plan_vivo.con_pausas(cfg, hoy)
    inicio = date.fromisoformat(cfg["plan_start"])
    sec = mt_semana.secuencia_de(cfg)
    i = (hoy - inicio).days // 7
    n = sec[i] if 0 <= i < len(sec) else None
    if n is None:
        return vacio
    ligas = {"propuesta_url": "/plan/propuesta.json", "plan_nuevo_url": "/plan/nuevo", "retomar_url": "/plan/retomar"}

    def fechas(k: int) -> dict:
        d = inicio + timedelta(weeks=k)
        return {"desde": d.isoformat(), "hasta": (d + timedelta(days=6)).isoformat()}
    pasada = None
    j = next((k for k in range(i - 1, -1, -1) if sec[k] is not None), None)
    if j is not None and sec[j] < n:
        pasada = {"semana": sec[j], "sigue": n, **fechas(j)}
    opciones = []
    for x in range(1, n):
        if pasada and x == pasada["semana"]:
            continue
        k = next((k for k in range(i - 1, -1, -1) if sec[k] == x), None)   # la última vuelta que se vivió
        if k is not None:
            opciones.append({"semana": x, **fechas(k)})
    despues = [x for x in sec if x is not None and x > n]
    return {**ligas, "retomar_opciones": opciones, "repetir_pasada": pasada,
            "repetir_esta": {"semana": n, "sigue": min(despues) if despues else None}}


DIAS_REGRESO = 7   # an injury pause of at least this many days, and the days the «ease back in» note stays after closing it


def _ui_regreso(cfg: dict, hoy: date, idioma: str) -> str | None:
    """The note «you come back from an injury: take this week easy…» for the first `DIAS_REGRESO` days after closing an injury pause that
    lasted `DIAS_REGRESO` days or more. The engine has no reduced return week, so this is only advice (None otherwise)."""
    for e in cfg["eventos"]:
        if e["tipo"] != "lesion" or not e["hasta"]:
            continue
        desde, hasta = date.fromisoformat(e["desde"]), date.fromisoformat(e["hasta"])
        if (hasta - desde).days >= DIAS_REGRESO and 0 <= (hoy - hasta).days < DIAS_REGRESO:
            return i18n.t("motor.regreso_lesion", idioma)
    return None


def _ui_pausa(cfg: dict, hoy: date, pref: str, editable: bool, idioma: str) -> dict | None:
    """Banner «Plan en pausa desde el lunes 4 · Ya estoy bien» for an open injury or illness (Plan and Hoy paint it; Python writes every
    text). `url` closes the pause (None for whoever cannot edit: the banner still says it). Outside the cache: it depends on who looks."""
    ev = next((e for e in cfg["eventos"] if e["tipo"] in ("enfermedad", "lesion") and not e["hasta"]), None)
    if ev is None:
        return None
    t = lambda k, **v: i18n.t(f"motor.pausa_banner.{k}", idioma, **v)   # noqa: E731
    dias, meses = (i18n.t(f"motor.{k}", idioma).split(",") for k in ("dias_largos", "meses_largos"))
    desde = date.fromisoformat(ev["desde"])
    partes = [t("confirma")]
    if ev["tipo"] == "lesion" and (hoy - desde).days >= DIAS_REGRESO:
        partes.append(i18n.t("motor.regreso_lesion", idioma))   # the plan resumes at full volume: say to ease back in
    carrera = next((m["fecha"] for m in cfg.get("metas") or [] if m.get("en_plan") and m.get("fecha")), None) if cfg.get("pausas_ancladas") else None
    if carrera:
        f = date.fromisoformat(carrera)
        partes.append(t("carrera", fecha=t("fecha_es", dia=f.day, mes=meses[f.month - 1])))
    return {"titulo": t("titulo", dia=f"{dias[desde.weekday()]} {desde.day}"), "boton": t("boton"), "confirma": " ".join(partes),
            "url": f"{pref}/plan/evento/{ev['id']}/cerrar" if editable else None}


def _calcular_cacheado(db: Session, usuario: Usuario, ahora_utc: datetime | None = None, idioma: str | None = None,
                       aj=_CARGAR, cfg: dict | None = None) -> dict:
    """De la caché si la huella no cambió y tiene menos de 30 min; si no, recalcula.
    Con AHI_SIN_CACHE (la web local, `./run_web.sh`) ni la lee ni la escribe: la huella no cubre web/, así que verías datos
    viejos y producción podría servir los calculados con código a medias. `aj` y `cfg`: los ajustes y la config ya leídos por `calcular`."""
    if aj is _CARGAR:
        aj = db.get(Ajustes, usuario.id)
    cfg = config_de(db, usuario, idioma=idioma, aj=aj) if cfg is None else cfg
    idioma = cfg["idioma"]   # el de la petición, o el de la cuenta, o es: la caché lo lleva en su huella
    local = hora.local(ahora_utc or datetime.now(timezone.utc), cfg["timezone"])
    if os.environ.get("AHI_SIN_CACHE"):
        return _armar(db, usuario, aj.config if aj else {}, cfg, local, bool(aj))
    h = huella(db, usuario, local.date().isoformat(), idioma, aj)
    cache = db.get(CacheData, usuario.id)
    if cache and cache.huella == h and ahora() - cache.calculado < timedelta(minutes=MINUTOS_CACHE):
        return cache.contenido
    salida = _armar(db, usuario, aj.config if aj else {}, cfg, local, bool(aj))
    try:
        with db.begin_nested():   # dos peticiones a la vez: si la otra ya guardó (o borró) la fila, esta sirve lo suyo sin guardarlo
            if cache is None:
                db.add(CacheData(usuario_id=usuario.id, contenido=salida, huella=h))
            else:
                cache.contenido, cache.huella, cache.calculado = salida, h, ahora()
    except (IntegrityError, StaleDataError):
        log.info("caché de usuario %s: otra petición la guardó primero", usuario.id)
    db.commit()
    return salida


def calcular_propuesta(db: Session, usuario: Usuario, crudo_nuevo: dict, ahora_utc: datetime | None = None, idioma: str | None = None,
                       plan: dict | None = None, editable: bool = True) -> dict:
    """data.json que tendría la persona con `crudo_nuevo` en lugar de sus ajustes: no lee ni escribe la caché ni la base.
    Con `plan` (uno propuesto, sin guardar) se usa ese en vez del guardado y la persona cuenta como con plan; `editable=False` quita las ligas de editar."""
    cfg = config_de(db, usuario, idioma=idioma, crudo_nuevo=crudo_nuevo)
    if plan is not None:
        cfg = {**cfg, "sin_plan": False}
    local = hora.local(ahora_utc or datetime.now(timezone.utc), cfg["timezone"])
    return _armar(db, usuario, crudo_nuevo, cfg, local, editable, plan)


def engine_inputs(db: Session, usuario: Usuario, crudo: dict, cfg: dict, local: datetime, plan_propuesto: dict | None = None):
    """(data, plan, config) exactly as the engine reads them for this person on `local`."""
    cfg = plan_vivo.con_pausas(cfg, local.date())
    if cfg["sin_plan"]:   # sin plan: el motor corre con un plan vacío (nadie edita sesiones que no hay)
        plan = {"start": cfg["plan_start"], "weeks": []}
    else:
        plan = plan_vivo.plan_efectivo(plan_propuesto if plan_propuesto is not None else plan_de(db, usuario), cfg, local.date())
    ultima = tubo.ultima_subida(db, usuario.id)
    cfg = {**cfg, "garmin_conectado": bool(usuario.repo_id), "garmin_ultima_subida": ultima if usuario.repo_id else None,
           "garmin_historial_pendiente": bool(usuario.historial_pendiente)}
    return datos_de(db, usuario, crudo), plan, cfg


def pagina_de_actividades(db: Session, usuario: Usuario, tipo: str, antes: str | None, *, ahora_utc: datetime | None = None,
                          idioma: str | None = None) -> dict:
    """A page of the person's full activity list (`build.activity_page`), with the same privacy check as the data.json."""
    aj = db.get(Ajustes, usuario.id)
    cfg = config_de(db, usuario, idioma=idioma, aj=aj)
    local = hora.local(ahora_utc or datetime.now(timezone.utc), cfg["timezone"])
    data, plan, cfg = engine_inputs(db, usuario, aj.config if aj else {}, cfg, local)
    page = build.activity_page(data, plan, cfg, local, tipo, antes)
    problemas = validar.problemas_de_filas(page)
    if problemas:
        log.error("actividades de usuario %s no cumplen la lista blanca: %s", usuario.id, problemas)
        raise DataInvalido(problemas)
    return page


def _armar(db: Session, usuario: Usuario, crudo: dict, cfg: dict, local: datetime, con_ajustes: bool, plan_propuesto: dict | None = None) -> dict:
    """El motor con la config y el plan (más los datos) de la persona; pasa por la lista blanca. Compartido por la caché y la propuesta."""
    data, plan, cfg = engine_inputs(db, usuario, crudo, cfg, local, plan_propuesto)
    cfg = {**cfg, "editar_urls": editar_urls(plan) if con_ajustes else {}}
    salida = build.build(data, plan, cfg, local)
    problemas = validar.problemas(salida)
    if problemas:
        log.error("data.json de usuario %s no cumple la lista blanca: %s", usuario.id, problemas)
        raise DataInvalido(problemas)
    return salida
