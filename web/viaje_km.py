"""Tu viaje: los km de una persona, por SQL, desde una fecha. Solo correr y caminar (de Garmin o a mano); nunca los pasos del día.
Devuelve únicamente (fecha, km): nunca ids, nombres de actividades ni GPS. No calcula el `data.json` de nadie."""
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from .modelos import ActividadManual, DatoGarmin

# typeKey de Garmin que suman: correr (los `run_types` del motor) y caminar. Los de a mano: correr, caminar y senderismo.
CORRER = ("running", "treadmill_running", "trail_running", "track_running", "virtual_run", "indoor_running", "ultra_run")
CAMINAR = ("walking", "casual_walking", "speed_walking", "hiking", "indoor_walking")
MANUAL = ("correr", "caminar", "senderismo")
TOLERANCIA = 0.05   # una a mano repite una de Garmin si es del mismo día y clase y su distancia difiere menos de 5 %


def _clase(type_key: str) -> str:
    return "correr" if type_key in CORRER else "caminar"


def de_persona(db: Session, usuario_id: int, desde: date) -> list[tuple[date, float]]:
    """[(fecha, km)] ordenada, de las actividades con fecha >= `desde`. El motor no quita duplicados entre Garmin y a mano; aquí,
    para no contar dos veces una corrida que se anotó a mano y luego llegó de Garmin, una a mano se descarta si hay una de Garmin
    el mismo día, de la misma clase (correr/caminar) y con distancia parecida (±5 %)."""
    c = DatoGarmin.contenido
    tipo = c[("activityType", "typeKey")].as_string()
    inicio = c["startTimeLocal"].as_string()
    filas = db.execute(select(inicio, tipo, c["distance"].as_float()).where(
        DatoGarmin.usuario_id == usuario_id, DatoGarmin.tipo == "actividad", tipo.in_(CORRER + CAMINAR),
        inicio >= desde.isoformat())).all()
    garmin = []
    for ini, t, dist in filas:
        if ini and dist and dist > 0:
            garmin.append((date.fromisoformat(ini[:10]), _clase(t), dist / 1000))
    manuales = db.execute(select(ActividadManual.fecha, ActividadManual.tipo, ActividadManual.distancia_m).where(
        ActividadManual.usuario_id == usuario_id, ActividadManual.fecha >= desde, ActividadManual.tipo.in_(MANUAL),
        ActividadManual.distancia_m > 0)).all()
    salida = [(f, km) for f, _, km in garmin]
    for f, t, dist in manuales:
        km = dist / 1000
        clase = "correr" if t == "correr" else "caminar"
        if any(gf == f and gc == clase and abs(gk - km) <= TOLERANCIA * max(gk, km) for gf, gc, gk in garmin):
            continue
        salida.append((f, km))
    return sorted(salida, key=lambda a: a[0])
