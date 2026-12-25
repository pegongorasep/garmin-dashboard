"""Actividades registradas a mano (parte 2, E4): tipos, validación y la forma de Garmin con que entran al motor.
La nota es privada: nunca entra a la actividad que ve el motor (ni, por tanto, a data.json, grupos o feed)."""
import re
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from dashboard.construir import comun
from dashboard.metricas import semana as mt_semana
from dashboard import plan_i18n
from dashboard import unidades as unidades_mod

from .modelos import ActividadManual

# clave -> typeKey con que entra al motor, unidad de la distancia («km», «m» u «oculta») y si es obligatoria.
# Categoría de cada typeKey: `metrics.CATEGORIA_MANUAL` (mapa fijo, decisión 6).
TIPOS = {
    "correr": {"type_key": "running", "unidad": "km", "obligatoria": True},
    "caminar": {"type_key": "walking", "unidad": "km", "obligatoria": True},
    "crossfit": {"type_key": "hiit", "unidad": "oculta", "obligatoria": False},
    "gimnasio": {"type_key": "strength_training", "unidad": "oculta", "obligatoria": False},
    "bicicleta": {"type_key": "cycling", "unidad": "km", "obligatoria": False},
    "natacion": {"type_key": "lap_swimming", "unidad": "m", "obligatoria": False},
    "senderismo": {"type_key": "hiking", "unidad": "km", "obligatoria": False},
    "eliptica": {"type_key": "elliptical", "unidad": "oculta", "obligatoria": False},
    "yoga": {"type_key": "yoga", "unidad": "oculta", "obligatoria": False},
    "deporte": {"type_key": "sport", "unidad": "oculta", "obligatoria": False},
    "otra": {"type_key": "other", "unidad": "km", "obligatoria": False},   # distancia opcional
}
MAX_NOTA = 280
MAX_DURACION_S = 24 * 3600
MAX_DISTANCIA_M = 1_000_000


def _num(texto) -> float | None:
    """Número con coma o punto decimal; None si está vacío; ValueError si no es número."""
    t = str(texto if texto is not None else "").strip().replace(",", ".")
    if not t:
        return None
    n = float(t)
    if n != n or n in (float("inf"), float("-inf")):
        raise ValueError(t)
    return n


def _tiempo(texto) -> int | None:
    """«h:mm:ss» o «mm:ss» (también «h:mm:ss» con ceros de más) en segundos; None si está vacío; ValueError si no vale."""
    t = str(texto if texto is not None else "").strip()
    if not t:
        return None
    if re.fullmatch(r"\d{1,3}", t):   # «29» = 29 minutes
        return int(t) * 60
    if not re.fullmatch(r"\d{1,3}(:\d{1,2}){1,2}", t):
        raise ValueError(t)
    partes = [int(x) for x in t.split(":")]
    if any(p >= 60 for p in partes[1:]):
        raise ValueError(t)
    s = 0
    for p in partes:
        s = s * 60 + p
    return s


# Plausibility (decided in Python, one place). Two levels, both only for activities typed by a person (never the apps/watch):
#  - IMPOSSIBLE (hard stop, cannot be confirmed): faster than RITMO_IMPOSIBLE_S_KM, or longer than MAX_KM_IMPOSIBLE
#    (a duration over 24 h is already rejected by MAX_DURACION_S in `validar`).
#  - UNUSUAL (asks «¿Seguro?» once): faster than RITMO_MIN_S_KM, or longer than MAX_KM_SOSPECHOSO.
# Paces are in seconds per km. Slow paces are never blocked.
RITMO_IMPOSIBLE_S_KM = {"caminar": 210, "senderismo": 210, "correr": 150}   # walking/hiking faster than 3:30/km, running faster than 2:30/km
RITMO_MIN_S_KM = {"caminar": 240, "senderismo": 240, "correr": 150}   # walking faster than 4:00/km, running faster than 2:30/km
MAX_KM_IMPOSIBLE = 300
MAX_KM_SOSPECHOSO = 100
_CON_RITMO = ("correr", "caminar", "senderismo", "bicicleta", "otra")


def _resumen(datos: dict, unidades) -> dict:
    """What the plausibility messages say: distance in the person's unit, time as «1 h 02 min», and the pace per km or per mile."""
    km = datos["distancia_m"] / 1000
    s = datos["duracion_s"]
    mins = round(s / 60)
    tiempo = f"{mins // 60} h {mins % 60:02d} min" if mins >= 60 else f"{mins} min"
    ritmo_s = round(unidades_mod.pace(s / km, unidades))
    return {"km": f"{unidades_mod.distance(km, unidades, 1):.1f}".rstrip("0").rstrip("."), "min": mins, "tiempo": tiempo,
            "ritmo": f"{ritmo_s // 60}:{ritmo_s % 60:02d}", "unidad": unidades_mod.label(unidades), "tipo": datos["tipo"]}


def _revisable(datos: dict) -> bool:
    return datos.get("tipo") in _CON_RITMO and bool(datos.get("distancia_m")) and bool(datos.get("duracion_s"))


def imposible(datos: dict, unidades="km") -> dict | None:
    """Summary dict if the values cannot be real (hard stop; the form comes back with the pace named); None otherwise."""
    if not _revisable(datos):
        return None
    km = datos["distancia_m"] / 1000
    limite = RITMO_IMPOSIBLE_S_KM.get(datos["tipo"])
    if km > MAX_KM_IMPOSIBLE or (limite and datos["duracion_s"] / km < limite):
        return _resumen(datos, unidades)
    return None


MUCHO_KM, MUCHO_VECES, MUCHO_KM_SIN_HISTORIAL, SEMANAS_USUAL = 30, 3, 60, 8   # «far above what this person usually logs»


def mayor_reciente_km(db: Session, usuario_id: int, hoy: date) -> float:
    """The longest single run or walk (km) of the last 8 weeks, from every source; 0 with no history."""
    from . import viaje_km
    return max((km for _, km in viaje_km.de_persona(db, usuario_id, hoy - timedelta(weeks=SEMANAS_USUAL))), default=0.0)


def sospechosa(datos: dict, unidades="km", usual_km: float | None = None) -> dict | None:
    """Summary dict if the values look like a typo (too fast for walking or running, over 100 km, or — with `usual_km`, the longest of the last
    8 weeks, 0 = no history — far above what the person usually logs: over 30 km and 3x that, or over 60 km with no history); None if fine."""
    if not _revisable(datos):
        return None
    km = datos["distancia_m"] / 1000
    limite = RITMO_MIN_S_KM.get(datos["tipo"])
    if km > MAX_KM_SOSPECHOSO or (limite and datos["duracion_s"] / km < limite):
        return _resumen(datos, unidades)
    if usual_km is not None and datos["tipo"] in ("correr", "caminar", "senderismo"):
        if km > MUCHO_KM_SIN_HISTORIAL if not usual_km else (km > MUCHO_KM and km > MUCHO_VECES * usual_km):
            return {**_resumen(datos, unidades), "mucho": True}
    return None


def repetida(db: Session, usuario_id: int, datos: dict) -> bool:
    """True when the person already has a visible activity that day with the same type, distance and time (a double tap or a second
    save of the same walk). Only a soft warning: the form asks «¿Guardar otra?» once and never blocks."""
    return db.scalar(select(ActividadManual.id).where(
        ActividadManual.usuario_id == usuario_id, ActividadManual.oculta.is_(False), ActividadManual.fecha == datos["fecha"],
        ActividadManual.tipo == datos["tipo"], ActividadManual.distancia_m == datos.get("distancia_m"),
        ActividadManual.duracion_s == datos["duracion_s"]).limit(1)) is not None


def firma_confirmacion(datos: dict) -> str:
    """What the «¿Seguro?» confirmation is tied to: the values it asked about. Changing either one asks again."""
    return f"{datos['tipo']}|{datos['distancia_m']}|{datos['duracion_s']}"


def opciones_sesion(plan: dict, cfg: dict, fecha: date, minutos: float | None) -> list:
    """[(id, nombre, minutos)] de las sesiones de la semana del plan de `fecha` que una corrida de `minutos` alcanzó
    (minutos + `tolerancia_facil_min` ≥ los de la sesión; todas: fáciles, calidad, larga y prueba). Sin plan, en pausa o fuera de él: [].
    `cfg` ya trae `pausas`."""
    if not plan or not plan.get("weeks") or minutos is None or minutos <= 0:
        return []
    n = mt_semana.semana_del_plan(fecha, cfg)
    semana = comun.semana_en(plan, n, comun.monday(fecha)) if n is not None else None
    if semana is None:
        return []
    tol = cfg.get("tolerancia_facil_min", 2)
    return [(s["id"], plan_i18n.nombre(s["name"]), s["minutes"]) for s in semana["sessions"] if minutos + tol >= s["minutes"]]


def validar(form, hoy: date, opciones=None, unidades="km") -> tuple[dict | None, dict]:
    """(datos, errores). `datos` = columnas de ActividadManual (sin usuario) o None si hay errores; `errores` = {campo: clave i18n}.
    `hoy` es la fecha de hoy en la zona de la persona (no se aceptan fechas futuras). `opciones` = función (fecha, minutos) -> [(id, nombre,
    minutos)] de las sesiones que se pueden elegir; sin ella, cualquier `sesion` no vacía es error.
    `unidades` («km» o «mi»): la unidad en que se escribe la distancia de los tipos en km; se guarda en metros (la natación siempre escribe metros)."""
    g = lambda k: (form.get(k) or "") if hasattr(form, "get") else ""   # noqa: E731
    errores: dict = {}
    tipo = str(g("tipo")).strip()
    if tipo not in TIPOS:
        errores["tipo"] = "web.manual.err.tipo"
        info = {"unidad": "oculta", "obligatoria": False}
    else:
        info = TIPOS[tipo]
    fecha = None
    try:
        fecha = date.fromisoformat(str(g("fecha")).strip())
        if fecha > hoy:
            errores["fecha"] = "web.manual.err.fecha_futura"
        elif fecha.year < 2000:
            errores["fecha"] = "web.manual.err.fecha"
    except ValueError:
        errores["fecha"] = "web.manual.err.fecha"
    distancia_m = None
    if info["unidad"] != "oculta":
        try:
            d = _num(g("distancia"))
            if d is None:
                if info["obligatoria"]:
                    errores["distancia"] = "web.manual.err.distancia_falta"
            elif d <= 0 or (d if info["unidad"] == "m" else unidades_mod.to_meters(d, unidades)) > MAX_DISTANCIA_M:
                errores["distancia"] = "web.manual.err.distancia"
            else:
                distancia_m = round(d if info["unidad"] == "m" else unidades_mod.to_meters(d, unidades))
        except ValueError:
            errores["distancia"] = "web.manual.err.distancia"
    duracion_s = None
    try:
        duracion_s = _tiempo(g("tiempo"))
        if duracion_s is None:
            errores["tiempo"] = "web.manual.err.tiempo_falta"
        elif not 0 < duracion_s <= MAX_DURACION_S:
            errores["tiempo"] = "web.manual.err.tiempo"
    except ValueError:
        errores["tiempo"] = "web.manual.err.tiempo"
    esfuerzo = fc_prom = None
    try:
        e = _num(g("esfuerzo"))
        if e is not None:
            if e != int(e) or not 1 <= e <= 10:
                raise ValueError
            esfuerzo = int(e)
    except ValueError:
        errores["esfuerzo"] = "web.manual.err.esfuerzo"
    try:
        f = _num(g("fc_prom"))
        if f is not None:
            if f != int(f) or not 30 <= f <= 250:
                raise ValueError
            fc_prom = int(f)
    except ValueError:
        errores["fc_prom"] = "web.manual.err.fc"
    nota = str(g("nota")).strip() or None
    if nota and len(nota) > MAX_NOTA:
        errores["nota"] = "web.manual.err.nota"
    sesion = str(g("sesion")).strip() or None
    if tipo != "correr":
        sesion = None   # solo las corridas eligen sesión
    elif sesion and fecha and duracion_s and "fecha" not in errores and "tiempo" not in errores:
        if opciones is None or sesion not in {o[0] for o in opciones(fecha, duracion_s / 60)}:
            errores["sesion"] = "web.manual.err.sesion"
    if errores:
        return None, errores
    return {"fecha": fecha, "tipo": tipo, "distancia_m": distancia_m, "duracion_s": duracion_s,
            "esfuerzo": esfuerzo, "fc_prom": fc_prom, "nota": nota, "sesion": sesion}, {}


def a_actividad(fila: ActividadManual) -> dict:
    """La fila con la forma de una actividad de Garmin para el motor. Sin la nota (es privada)."""
    info = TIPOS.get(fila.tipo) or TIPOS["otra"]
    a = {"id": f"m{fila.id}", "es_carrera": False, "manual": True,
         "startTimeLocal": f"{fila.fecha.isoformat()}T12:00:00",
         "activityType": {"typeKey": info["type_key"]},
         "distance": fila.distancia_m, "duration": fila.duracion_s}
    if fila.origen != "mano":
        a["desde_app"] = True   # came from a phone source (app / hc / apple): the UI must not label it «a mano»
    if fila.fc_prom is not None:
        a["averageHR"] = fila.fc_prom
    if fila.sesion and fila.tipo == "correr":
        a["sesion_elegida"] = fila.sesion   # solo para el motor (assign_sessions); nunca sale en data.json
    return a


def detalle_de(fila: ActividadManual) -> dict | None:
    """Lo que va en `details` de la actividad: el esfuerzo como `rpe`. None si no lo puso."""
    return {"rpe": fila.esfuerzo} if fila.esfuerzo is not None else None


def de_persona(db: Session, usuario_id: int) -> list[ActividadManual]:
    return list(db.scalars(select(ActividadManual).where(ActividadManual.usuario_id == usuario_id, ActividadManual.oculta.is_(False))
                           .order_by(ActividadManual.fecha, ActividadManual.id)))


def _hms(s: int) -> str:
    h, resto = divmod(int(s), 3600)
    m, seg = divmod(resto, 60)
    return f"{h}:{m:02d}:{seg:02d}" if h else f"{m}:{seg:02d}"


def ritmo(fila: ActividadManual, unidades="km") -> str | None:
    """Ritmo de la actividad: «m:ss» por km o milla (tipos en km) o por 100 m (natación); None si no hay distancia."""
    info = TIPOS.get(fila.tipo) or TIPOS["otra"]
    if not fila.distancia_m or info["unidad"] == "oculta":
        return None
    if info["unidad"] == "m":
        return _hms(round(fila.duracion_s * 100 / fila.distancia_m))
    return _hms(round(unidades_mod.pace(fila.duracion_s * 1000 / fila.distancia_m, unidades)))


def unidad_ritmo(tipo: str, unidades="km") -> str:
    return "100 m" if (TIPOS.get(tipo) or {}).get("unidad") == "m" else unidades_mod.label(unidades)


def valores_de(fila: ActividadManual, unidades="km") -> dict:
    """La fila como valores de formulario (para editar)."""
    info = TIPOS.get(fila.tipo) or TIPOS["otra"]
    dist = ""
    if fila.distancia_m and info["unidad"] != "oculta":
        dist = str(fila.distancia_m) if info["unidad"] == "m" else f"{unidades_mod.distance(fila.distancia_m / 1000, unidades, 2):g}"
    return {"tipo": fila.tipo, "fecha": fila.fecha.isoformat(), "distancia": dist, "tiempo": _hms(fila.duracion_s),
            "esfuerzo": "" if fila.esfuerzo is None else str(fila.esfuerzo),
            "fc_prom": "" if fila.fc_prom is None else str(fila.fc_prom), "nota": fila.nota or "",
            "sesion": fila.sesion or ""}
