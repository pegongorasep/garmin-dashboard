"""Tu viaje: los km de una persona, por SQL, desde una fecha. Solo correr y caminar (de Garmin o a mano); nunca los pasos del día.
Devuelve únicamente (fecha, km): nunca ids, nombres de actividades ni GPS. No calcula el `data.json` de nadie."""
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from dashboard import viaje as v

from .modelos import ActividadManual, AvisoOculto, DatoGarmin

# typeKey de Garmin que suman: correr (los `run_types` del motor) y caminar. Los de a mano: correr, caminar y senderismo.
CORRER = ("running", "treadmill_running", "trail_running", "track_running", "virtual_run", "indoor_running", "ultra_run")
CAMINAR = ("walking", "casual_walking", "speed_walking", "hiking", "indoor_walking")
MANUAL = ("correr", "caminar", "senderismo")
TOLERANCIA = 0.05   # una a mano repite una de Garmin si es del mismo día y clase y su distancia difiere menos de 5 %


def _clase(type_key: str) -> str:
    return "correr" if type_key in CORRER else "caminar"


def de_personas(db: Session, ids, desde: date) -> dict[int, list[tuple[date, float]]]:
    """{usuario_id: [(fecha, km)]} de varias personas con DOS consultas en total (una de Garmin y una de a mano), sin importar cuántas
    sean. Misma regla que `de_persona`; cada persona sale con su lista (vacía si no tiene)."""
    return {i: [(f, km) for f, _, km in a] for i, a in con_clase(db, ids, desde).items()}


def con_clase(db: Session, ids, desde: date) -> dict[int, list[tuple[date, str, float]]]:
    """Lo mismo que `de_personas` pero con la clase de cada actividad: [(fecha, «correr»|«caminar», km)]."""
    ids = list(dict.fromkeys(ids))
    if not ids:
        return {}
    c = DatoGarmin.contenido
    tipo = c[("activityType", "typeKey")].as_string()
    inicio = c["startTimeLocal"].as_string()
    filas = db.execute(select(DatoGarmin.usuario_id, inicio, tipo, c["distance"].as_float()).where(
        DatoGarmin.usuario_id.in_(ids), DatoGarmin.tipo == "actividad", tipo.in_(CORRER + CAMINAR),
        inicio >= desde.isoformat())).all()
    garmin: dict[int, list] = {i: [] for i in ids}
    for uid, ini, t, dist in filas:
        if ini and dist and dist > 0:
            garmin[uid].append((date.fromisoformat(ini[:10]), _clase(t), dist / 1000))
    manuales = db.execute(select(ActividadManual.usuario_id, ActividadManual.fecha, ActividadManual.tipo, ActividadManual.distancia_m).where(
        ActividadManual.usuario_id.in_(ids), ActividadManual.fecha >= desde, ActividadManual.tipo.in_(MANUAL),
        ActividadManual.distancia_m > 0, ActividadManual.oculta.is_(False))).all()
    salida = {i: list(garmin[i]) for i in ids}
    for uid, f, t, dist in manuales:
        km = dist / 1000
        clase = "correr" if t == "correr" else "caminar"
        if any(gf == f and gc == clase and abs(gk - km) <= TOLERANCIA * max(gk, km) for gf, gc, gk in garmin[uid]):
            continue
        salida[uid].append((f, clase, km))
    return {i: sorted(a, key=lambda x: x[0]) for i, a in salida.items()}


def de_persona(db: Session, usuario_id: int, desde: date) -> list[tuple[date, float]]:
    """[(fecha, km)] ordenada, de las actividades con fecha >= `desde`. El motor no quita duplicados entre Garmin y a mano; aquí,
    para no contar dos veces una corrida que se anotó a mano y luego llegó de Garmin, una a mano se descarta si hay una de Garmin
    el mismo día, de la misma clase (correr/caminar) y con distancia parecida (±5 %)."""
    return de_personas(db, [usuario_id], desde)[usuario_id]


SEMANAS_VERSION = 8   # how far back `version_sugerida` looks


def version_sugerida(db: Session, usuario_id: int, hoy: date) -> str:
    """The version a new trip is preselected in: «caminar» if, in the last 8 weeks, most of the person's runs and walks are walks or they have
    walks and no runs, or if they answered «No tengo reloj» and have no runs; «correr» otherwise (also with no activity at all). Only counts, never anything about the activities."""
    actividades = con_clase(db, [usuario_id], hoy - timedelta(weeks=SEMANAS_VERSION))[usuario_id]
    caminatas = sum(1 for _, clase, _ in actividades if clase == "caminar")
    corridas = len(actividades) - caminatas
    if caminatas and (corridas == 0 or caminatas > corridas):
        return "caminar"
    if corridas == 0 and db.get(AvisoOculto, (usuario_id, "paso_reloj")) is not None:   # answered «No tengo reloj» and has not run
        return "caminar"
    return "correr"


def gastado_de(t, actividades: list) -> float:
    """A tramo's carried discount capped by what existed the day it was opened (`dashboard.viaje.descuento_vigente`); `actividades` are
    already without its `previo_km`. The cap day is the later of `abierto` and the creation day (so a clock quirk never trims more); tramos
    from before `abierto` existed use their creation day plus one (safe in any time zone). This is what the NEXT tramo inherits."""
    creado = t.creado.date() if t.creado else None
    if t.abierto is not None:
        abierto = max(t.abierto, creado) if creado else t.abierto
    else:
        abierto = creado + timedelta(days=1) if creado else None
    return v.descuento_vigente(actividades, t.desde, t.descuento_km, abierto)


def descuento_de(t, actividades: list) -> float:
    """What is taken off this tramo's km: `gastado_de` plus the leftovers kept saved (`retenido_km`) so they do not count on this route."""
    return gastado_de(t, actividades) + (getattr(t, "retenido_km", None) or 0.0)
