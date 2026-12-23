"""Quiet warnings about missing watch data, only for the native apps: reads what arrived and what the phone last reported, and lets
`dashboard/metricas/watch.py` decide. No routes; `sitio.data_de` and Ajustes call it."""
import logging
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from dashboard.metricas import watch

from .modelos import ActividadManual, AvisoOculto, ConexionFuente, Noche, RestingHeartRate
from .primer_inicio import FUENTES_TELEFONO
from .sources.store import diagnostics_of

log = logging.getLogger(__name__)
HISTORY = 200


def _phone(db: Session, user_id: int) -> tuple[list | None, bool]:
    """(Android's granted permissions or None when the phone does not say, iOS never asked for sleep), from the latest diagnostics."""
    reports = [d.datos for d in diagnostics_of(db, user_id) if "permisos" in d.datos]
    if not reports:
        return None, False
    latest = reports[0]
    if "android" in latest:
        return list(latest["permisos"]), False
    asked = next((r for r in reports if "sueno_intervalos" in r), {})
    return None, asked.get("sueno_pedir") == "si"


def state(db: Session, user_id: int, today: date) -> dict | None:
    """`watch.warnings` plus `ios_never_asked_sleep` and `has_workouts`; None without an active phone connection."""
    active = select(ConexionFuente.id).where(ConexionFuente.usuario_id == user_id, ConexionFuente.revoked_at.is_(None)).limit(1)
    if db.scalar(active) is None:
        return None
    permissions, never_asked = _phone(db, user_id)
    rows = db.execute(select(ActividadManual.fecha, ActividadManual.id, ActividadManual.fc_prom)
                      .where(ActividadManual.usuario_id == user_id, ActividadManual.origen.in_(FUENTES_TELEFONO))
                      .order_by(ActividadManual.fecha.desc(), ActividadManual.id.desc()).limit(HISTORY)).all()[::-1]
    nights = db.execute(select(Noche.fecha, Noche.dormido_s, Noche.vfc_ms).where(Noche.usuario_id == user_id)
                        .order_by(Noche.fecha.desc()).limit(HISTORY)).all()
    resting = list(db.scalars(select(RestingHeartRate.fecha).where(RestingHeartRate.usuario_id == user_id)
                              .order_by(RestingHeartRate.fecha.desc()).limit(HISTORY)))
    hidden = set(db.scalars(select(AvisoOculto.aviso_id).where(AvisoOculto.usuario_id == user_id)))
    out = watch.warnings(today, [(day, f"m{i}", bpm is not None) for day, i, bpm in rows],
                         [day for day, seconds, _ in nights if seconds], [day for day, _, ms in nights if ms is not None],
                         resting, permissions, hidden)
    return {**out, "permissions": permissions, "ios_never_asked_sleep": never_asked, "has_workouts": bool(rows)}


def _night_card(card: dict | None, found: dict) -> dict | None:
    """The sleep card with its permission or stopped line; a card with data stays as it is."""
    if card and card.get("rows"):
        return card
    empty = {"date": None, "back": None, "stages": None, "rows": [], "history": None}
    if "sleep" in found["missing"]:
        return {**empty, "missing": "permiso"}
    if found["sleep_nights"] is not None:
        return {**empty, "missing": "parado", "nights": found["sleep_nights"]}
    if card is None or found["permissions"] is not None:   # granted and nothing yet: the watch's business
        return None
    # iOS does not say what was granted: keep asking only while it was never asked or nothing arrives at all
    return card if found["ios_never_asked_sleep"] or not found["has_workouts"] else None


def apply(db: Session, user_id: int, data: dict, today: date) -> dict:
    """data.json with `ui.avisos_reloj` {hoy, sin_pulso} and the sleep card line. Never breaks the data.json."""
    try:
        found = state(db, user_id, today)
    except Exception:   # noqa: BLE001 - the page works without warnings
        log.exception("watch warnings of user %s", user_id)
        db.rollback()
        return data
    if found is None:
        return data
    return {**data, "sleep_card": _night_card(data.get("sleep_card"), found),
            "ui": {**data["ui"], "avisos_reloj": {"hoy": found["summary"], "sin_pulso": found["heart"]}}}


def something_missing(db: Session, user_id: int, today: date) -> bool:
    """The dot of Ajustes: it stays even after «Ahora no»."""
    found = state(db, user_id, today)
    return bool(found and (found["missing"] or found["stopped"] or found["sleep_nights"] is not None or found["heart"]))
