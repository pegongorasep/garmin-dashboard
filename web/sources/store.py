"""Idempotent storage of phone-source uploads. Heart-rate samples live apart (`activity_heart_rate`), like `RutaSalida`."""
import sqlalchemy as sa
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..modelos import ActividadManual, ActivityHeartRate, RestingHeartRate, SourceDiagnostic, ahora

KEEP_DIAGNOSTICS = 20
FIELDS = ("fecha", "tipo", "distancia_m", "duracion_s", "fc_prom", "fc_max", "inicio", "fin", "zona")


def find(db: Session, user_id: int, source: str, source_id: str) -> ActividadManual | None:
    return db.scalar(select(ActividadManual).where(ActividadManual.usuario_id == user_id, ActividadManual.origen == source,
                                                   ActividadManual.source_id == source_id))


def _mean(samples: list) -> int | None:
    return round(sum(b for _, b in samples) / len(samples)) if samples else None


def upsert_activity(db: Session, user_id: int, source: str, a: dict) -> str:
    """Insert or update one activity; returns «new», «updated» or «same». `actualizada` moves only when a field changed.
    Does not commit."""
    values = {k: a[k] for k in FIELDS}
    if values["fc_prom"] is None and a["fc"]:
        values["fc_prom"] = _mean(a["fc"])
    row = find(db, user_id, source, a["id"])
    if row is None:
        row = ActividadManual(usuario_id=user_id, origen=source, source_id=a["id"], **values)
        db.add(row)
        db.flush()
        result = "new"
    else:
        changed = {k: v for k, v in values.items() if getattr(row, k) != v}
        for k, v in changed.items():
            setattr(row, k, v)
        if changed:
            row.actualizada = ahora()
        result = "updated" if changed else "same"
    if a["fc"] is not None:
        hr = db.scalar(select(ActivityHeartRate).where(ActivityHeartRate.actividad_id == row.id))
        if hr is None:
            db.add(ActivityHeartRate(actividad_id=row.id, samples=a["fc"]))
        elif hr.samples != a["fc"]:
            hr.samples = a["fc"]
    return result


def delete_activities(db: Session, user_id: int, source: str, source_ids: list[str]) -> int:
    """Delete the matching activities and their samples (the same path as deleting a manual one). Does not commit."""
    n = 0
    for sid in source_ids:
        row = find(db, user_id, source, sid)
        if row is not None:
            delete_row(db, row)
            n += 1
    return n


def delete_row(db: Session, row: ActividadManual) -> None:
    from .. import salidas
    salidas.borrar_ruta(db, row.id)   # also drops the heart-rate samples
    db.delete(row)


def upsert_resting(db: Session, user_id: int, source: str, rows: list[dict]) -> None:
    for r in rows:
        cur = db.scalar(select(RestingHeartRate).where(RestingHeartRate.usuario_id == user_id, RestingHeartRate.fecha == r["fecha"]))
        if cur is None:
            db.add(RestingHeartRate(usuario_id=user_id, fecha=r["fecha"], bpm=r["bpm"], fuente=source))
        else:
            cur.bpm, cur.fuente = r["bpm"], source
    db.flush()


def add_diagnostic(db: Session, user_id: int, source: str, data: dict) -> None:
    db.add(SourceDiagnostic(usuario_id=user_id, fuente=source, datos=data))
    db.flush()
    old = db.scalars(select(SourceDiagnostic.id).where(SourceDiagnostic.usuario_id == user_id).order_by(SourceDiagnostic.id.desc())
                     .offset(KEEP_DIAGNOSTICS)).all()
    if old:
        db.execute(sa.delete(SourceDiagnostic).where(SourceDiagnostic.id.in_(old)))


def diagnostics_of(db: Session, user_id: int) -> list[SourceDiagnostic]:
    return list(db.scalars(select(SourceDiagnostic).where(SourceDiagnostic.usuario_id == user_id).order_by(SourceDiagnostic.id.desc())))
