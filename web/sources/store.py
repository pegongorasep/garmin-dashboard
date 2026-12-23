"""Idempotent storage of phone-source uploads. Heart-rate samples live apart (`activity_heart_rate`), like `RutaSalida`."""
import json

import sqlalchemy as sa
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..modelos import ActividadManual, ActivityHeartRate, Noche, RestingHeartRate, SourceDiagnostic, ahora

KEEP_DIAGNOSTICS = 20
PAUSE_FIELDS = ("pausa_manual_s", "pausa_auto_s", "pausa_s")
RAW_FIELDS = ("tipo_origen", "pausas", "extras")
FIELDS = ("fecha", "tipo", "distancia_m", "duracion_s", "fc_prom", "fc_max", "inicio", "fin", "zona", *PAUSE_FIELDS, *RAW_FIELDS)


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
    if row is not None and all(a[k] is None for k in PAUSE_FIELDS) and any(getattr(row, k) is not None for k in PAUSE_FIELDS):
        # An old app version re-sends the activity without pauses: keep the stored pauses and the corrected duration.
        for k in (*PAUSE_FIELDS, "duracion_s"):
            values.pop(k)
    if row is not None:
        for k in RAW_FIELDS:   # a re-upload that does not carry a field keeps the stored value
            if a[k] is None:
                values.pop(k)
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


SLEEP_FIELDS = ("dormido_s", "profundo_s", "ligero_s", "rem_s", "despierto_s", "app")


def upsert_nights(db: Session, user_id: int, source: str, rows: list[dict], hrv_kind: str | None,
                  read_sleep: bool, read_hrv: bool) -> int:
    """A recomputed night replaces the stored one; returns how many were added or changed. An upload with no sleep (or no HRV)
    at all means that permission is missing, so it never erases what was stored for it. Does not commit."""
    stored = {n.fecha: n for n in db.scalars(select(Noche).where(Noche.usuario_id == user_id,
                                                                 Noche.fecha.in_([r["fecha"] for r in rows])))}
    changed_count = 0
    for r in rows:
        values = {"fuente": source}
        if read_sleep:
            values |= {k: r[k] for k in SLEEP_FIELDS}
        if read_hrv:
            values |= {"vfc_ms": r["vfc_ms"], "vfc_tipo": hrv_kind if r["vfc_ms"] is not None else None}
        row = stored.get(r["fecha"])
        if row is None:
            db.add(Noche(usuario_id=user_id, fecha=r["fecha"], **values))
            changed_count += 1
            continue
        changed = {k: v for k, v in values.items() if getattr(row, k) != v}
        if changed:
            for k, v in changed.items():
                setattr(row, k, v)
            row.actualizado = ahora()
            changed_count += 1
    db.flush()
    return changed_count


def add_diagnostic(db: Session, user_id: int, source: str, data: dict) -> None:
    db.add(SourceDiagnostic(usuario_id=user_id, fuente=source, datos=data))
    db.flush()
    old = db.scalars(select(SourceDiagnostic.id).where(SourceDiagnostic.usuario_id == user_id).order_by(SourceDiagnostic.id.desc())
                     .offset(KEEP_DIAGNOSTICS)).all()
    if old:
        db.execute(sa.delete(SourceDiagnostic).where(SourceDiagnostic.id.in_(old)))


def diagnostics_of(db: Session, user_id: int) -> list[SourceDiagnostic]:
    return list(db.scalars(select(SourceDiagnostic).where(SourceDiagnostic.usuario_id == user_id).order_by(SourceDiagnostic.id.desc())))


def diagnostic_lines(db: Session, user_id: int) -> list[str]:
    """One JSON line per stored diagnostic, newest first (`web.cli diagnostico-fuentes` and the admin panel)."""
    return [json.dumps({"fuente": d.fuente, "fecha": d.creado.isoformat(timespec="seconds"), **d.datos}, ensure_ascii=False)
            for d in diagnostics_of(db, user_id)]
