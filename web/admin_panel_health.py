"""The second half of /admin/panel: retention by signup week, what people use and system health.

Everything comes from the database (nothing is asked to Cloud Run, GitHub or anyone else during a request), with one query per figure.
"""
from collections import Counter
from datetime import date, datetime, timedelta

import sqlalchemy as sa
from sqlalchemy.orm import Session

from . import tubo
from .modelos import (ActividadManual, Cambio, ChatMensaje, Grupo, InBody, Sincronizacion, Subida, TokenOAuth, Viaje)

COHORT_WEEKS = 9   # signup weeks shown, and weeks of life per cohort (0..8)
WINDOW_DAYS = 30


def retention(rows: list[dict], actives: dict[date, set[int]], today: date) -> list[dict]:
    """Newest cohort first. A cell is None until that 7-day window of every member is over, or when it predates the usage data."""
    first_data = min(actives, default=None)
    opened: dict[int, set[date]] = {}
    for day, ids in actives.items():
        for uid in ids:
            opened.setdefault(uid, set()).add(day)
    monday = today - timedelta(days=today.weekday())
    out = []
    for back in range(COHORT_WEEKS):
        week = monday - timedelta(weeks=back)
        cohort = [(r["id"], date.fromisoformat(r["signup"])) for r in rows]
        cohort = [(uid, signup) for uid, signup in cohort if week <= signup < week + timedelta(days=7)]
        cells = []
        for n in range(COHORT_WEEKS):
            of = came = 0
            for uid, signup in cohort:
                start = signup + timedelta(weeks=n)
                end = start + timedelta(days=6)
                if first_data is None or end < first_data or end > today:
                    continue
                of += 1
                came += any(start <= d <= end for d in opened.get(uid, ()))
            cells.append({"came": came, "of": of} if of else None)
        out.append({"week": week.isoformat(), "created": len(cohort), "cells": cells})
    return out


def feature_use(db: Session, today: date, ids: set[int]) -> list[dict]:
    """Entries and people of the last 30 days, per feature."""
    since = today - timedelta(days=WINDOW_DAYS - 1)
    since_dt = datetime.combine(since, datetime.min.time())
    sources = (
        ("plans", Cambio.atleta_id, (Cambio.fecha >= since_dt, Cambio.descripcion.like("Plan nuevo%"))),
        ("groups", Grupo.creado_por, (Grupo.creado >= since_dt,)),
        ("chat", ChatMensaje.autor_id, (ChatMensaje.creado >= since_dt, ChatMensaje.tipo == "persona", ChatMensaje.borrado.is_(False))),
        ("trips", Viaje.usuario_id, (Viaje.creado >= since_dt, Viaje.usuario_id.is_not(None))),
        ("inbody", InBody.usuario_id, (InBody.fecha >= since.isoformat(),)),
        ("manual", ActividadManual.usuario_id, (ActividadManual.creada >= since_dt, ActividadManual.origen == "mano")),
        ("outings", ActividadManual.usuario_id, (ActividadManual.creada >= since_dt, ActividadManual.origen == "app")),
        ("coach", Cambio.atleta_id, (Cambio.fecha >= since_dt, Cambio.via == "coach")),
        ("ai", Cambio.atleta_id, (Cambio.fecha >= since_dt, Cambio.via == "ia")),
        ("mcp", TokenOAuth.usuario_id, (TokenOAuth.ultimo_uso >= since_dt,)),
    )
    out = []
    for key, owner, where in sources:
        per_person = db.execute(sa.select(owner, sa.func.count()).where(*where).group_by(owner)).all()
        live = [n for uid, n in per_person if uid in ids]
        out.append({"key": key, "entries": sum(live), "people": len(live)})
    return out


def health(db: Session, rows: list[dict], today: date, now: datetime) -> dict:
    since = datetime.combine(today - timedelta(days=WINDOW_DAYS - 1), datetime.min.time())
    ids = {r["id"] for r in rows}
    uploads = db.execute(sa.select(Subida.usuario_id, sa.func.count()).where(Subida.ok.is_(False), Subida.fecha >= since)
                         .group_by(Subida.usuario_id)).all()
    failed_uploads = [n for uid, n in uploads if uid in ids]
    syncs: Counter = Counter()
    for uid, code, n in db.execute(sa.select(Sincronizacion.usuario_id, Sincronizacion.error, sa.func.count()).where(
            Sincronizacion.estado == "error", Sincronizacion.creada >= since)
            .group_by(Sincronizacion.usuario_id, Sincronizacion.error)):
        if uid in ids:
            syncs[code or "otra"] += n
    versions = Counter((r["platform"], r["version"]) for r in rows if r["platform"] and r["version"])
    return {
        "tube": tubo.usage(db, now),
        "failed_uploads": sum(failed_uploads), "failed_upload_people": len(failed_uploads),
        "failed_syncs": sorted(syncs.items(), key=lambda x: (-x[1], x[0])),
        "phone_errors": [r for r in rows if r["error"]],
        "versions": [{"platform": p, "version": v, "people": n} for (p, v), n in sorted(versions.items(), reverse=True)],
    }
