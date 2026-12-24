"""One duplicate rule for every automatic source (phone GPS ▶ button, Health Connect, Apple Health) and the Garmin tube.
Two activities are the same one when they overlap more than half of the shorter. Garmin always wins; among phone rows the one with
heart rate wins, then hc/apple beat the ▶ button, then the earliest id. Rows of the same origin count too (two apps writing the same
run to Apple Health / Health Connect, e.g. the Workout app and adidas Running); hand-typed rows are never touched. Losers get `oculta`; nothing is ever deleted.
A run/walk with an impossible pace (the manual form's hard stop) is hidden the same way: accepted, never counted."""
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from dashboard.metricas import salida as mt_salida

from .. import hora, manual
from ..modelos import ActividadManual, DatoGarmin, RutaSalida, ahora

OVERLAP = 0.5   # more than half of the shorter activity inside the other = the same activity
PHONE_ORIGINS = ("app", "hc", "apple")
MIN_KM_PACE_CHECK = 1.0   # a short sprint can be legitimately fast: the pace rule only looks at 1 km or more


def impossible_pace(row: ActividadManual) -> bool:
    """True when a phone-source run/walk cannot be real (the manual form's hard stop: same threshold). It stays stored but hidden."""
    if not row.distancia_m or row.distancia_m < MIN_KM_PACE_CHECK * 1000:
        return False
    datos = {"tipo": row.tipo, "distancia_m": row.distancia_m, "duracion_s": row.duracion_s}
    return manual.imposible(datos) is not None


def _same(a_start: datetime, a_end: datetime, b_start: datetime, b_end: datetime) -> bool:
    """Symmetric: a short outing inside a long run counts, whichever of the two is the short one."""
    return max(mt_salida.fraccion_encimada(a_start, a_end, b_start, b_end),
               mt_salida.fraccion_encimada(b_start, b_end, a_start, a_end)) > OVERLAP


def _priority(row: ActividadManual) -> tuple:
    return (row.fc_prom is None, row.origen == "app", row.id)


def _garmin_intervals(db: Session, user_id: int, since) -> list[tuple[datetime, datetime]]:
    """Garmin activities as local-naive intervals (the tube whitelist carries only `startTimeLocal`, no GMT start)."""
    c = DatoGarmin.contenido
    start = c["startTimeLocal"].as_string()
    out = []
    for ini, dur in db.execute(select(start, c["duration"].as_float()).where(
            DatoGarmin.usuario_id == user_id, DatoGarmin.tipo == "actividad", start >= (since - timedelta(days=1)).isoformat())):
        try:
            a = datetime.fromisoformat(str(ini).replace(" ", "T")[:19])
        except ValueError:
            continue
        if dur and dur > 0:
            out.append((a, a + timedelta(seconds=dur)))
    return out


def hide_duplicates(db: Session, user_id: int) -> None:
    """Set `oculta` on the losing phone rows and clear it on rows that stopped being duplicates. Commits only if something changed."""
    rows = list(db.scalars(select(ActividadManual).where(
        ActividadManual.usuario_id == user_id, ActividadManual.origen.in_(PHONE_ORIGINS),
        ActividadManual.inicio.is_not(None), ActividadManual.fin.is_not(None))))
    if not rows:
        return
    outing_zone = dict(db.execute(select(RutaSalida.actividad_id, RutaSalida.resumen).where(RutaSalida.actividad_id.in_([r.id for r in rows]))).all())
    garmin = _garmin_intervals(db, user_id, min(r.fecha for r in rows))
    changed = False
    for r in rows:
        zone = r.zona or (outing_zone.get(r.id) or {}).get("zona") or "UTC"
        local_start = hora.local(r.inicio, zone).replace(tzinfo=None)
        local_end = hora.local(r.fin, zone).replace(tzinfo=None)
        duplicate = impossible_pace(r) or any(_same(local_start, local_end, a, b) for a, b in garmin) or any(
            o.id != r.id and not impossible_pace(o) and _same(r.inicio, r.fin, o.inicio, o.fin) and _priority(o) < _priority(r) for o in rows)
        if duplicate != r.oculta:
            r.oculta, r.actualizada, changed = duplicate, ahora(), True   # `actualizada` changes the data.json fingerprint
    if changed:
        db.commit()
