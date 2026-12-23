"""/admin/panel: activity and people, for the admin only (anyone else gets a 404). Read-only and server-rendered.

Unlike /admin/uso it shows names and e-mails (the owner asked for them), so nothing here may reach data.json or any other person.
Every figure comes from aggregate queries: the number of queries does not grow with the number of accounts.
"""
from datetime import date, datetime, timedelta, timezone

import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from . import admin_panel_health, auth, hora
from .admin import admin_de
from .atleta import crudo_de
from .deps import actual, get_db, render, settings as get_settings
from .modelos import (ActividadManual, ConexionFuente, DatoGarmin, Dispositivo, Noche, Plan, SourceDiagnostic, Subida, UsoDiario,
                      Usuario)
from .sources import store
from .sources.standard import SOURCES
from .tubo import USE_DAYS

router = APIRouter()
CHART_DAYS = 90
STOPPED_DAYS = 7   # had phone data and sent nothing for this long
CARD_ACTIVITIES = 10
CHART_HEIGHT = 100


def _accounts(db: Session, only: int | None = None) -> dict[int, Usuario]:
    """Live accounts, without deleted, merged or `.test` ones (the same people /admin/uso counts)."""
    query = sa.select(Usuario).where(Usuario.borrado.is_(None), Usuario.fusionada_en.is_(None))
    if only is not None:
        query = query.where(Usuario.id == only)
    return {u.id: u for u in db.scalars(query) if not auth.es_correo_prueba(u.correo)}


def _grouped(db: Session, owner, value, *where, only: int | None = None) -> dict:
    """{user id: value} with one GROUP BY query."""
    if only is not None:
        where = (*where, owner == only)
    return dict(db.execute(sa.select(owner, value).where(*where).group_by(owner)).all())


def _day(value) -> str | None:
    return str(value)[:10] if value else None


def people(db: Session, now: datetime, only: int | None = None) -> list[dict]:
    """One row per account. `now` is naive UTC."""
    accounts = _accounts(db, only)
    seen = _grouped(db, UsoDiario.usuario_id, sa.func.max(UsoDiario.dia), UsoDiario.evento == "abrir", only=only)

    # activity rows by origin: last workout and, for phone origins, which platform
    workouts: dict[int, list] = {}
    query = sa.select(ActividadManual.usuario_id, ActividadManual.origen, sa.func.max(ActividadManual.fecha),
                      sa.func.max(ActividadManual.creada)).where(ActividadManual.oculta.is_(False))
    if only is not None:
        query = query.where(ActividadManual.usuario_id == only)
    for uid, origin, day, created in db.execute(query.group_by(ActividadManual.usuario_id, ActividadManual.origen)):
        workouts.setdefault(uid, []).append((origin, day, created))

    nights: dict[int, list] = {}
    query = sa.select(Noche.usuario_id, Noche.fuente, sa.func.max(sa.case((Noche.dormido_s > 0, Noche.fecha))),
                      sa.func.max(Noche.actualizado), sa.func.count())
    if only is not None:
        query = query.where(Noche.usuario_id == only)
    for uid, source, day, updated, count in db.execute(query.group_by(Noche.usuario_id, Noche.fuente)):
        nights.setdefault(uid, []).append((source, day, updated, count))

    garmin_workout = _grouped(db, DatoGarmin.usuario_id, sa.func.max(DatoGarmin.contenido["startTimeLocal"].as_string()),
                              DatoGarmin.tipo == "actividad", only=only)
    garmin_night = _grouped(db, DatoGarmin.usuario_id, sa.func.max(DatoGarmin.clave), DatoGarmin.tipo == "sueno",
                            DatoGarmin.contenido["sleepTimeSeconds"].as_integer() > 0, only=only)
    tube_upload = _grouped(db, Subida.usuario_id, sa.func.max(Subida.fecha), Subida.ok.is_(True), only=only)
    connection = _grouped(db, ConexionFuente.usuario_id, sa.func.max(ConexionFuente.last_used_at), only=only)
    with_plan = set(_grouped(db, Plan.usuario_id, sa.func.count(), only=only))
    devices = _grouped(db, Dispositivo.usuario_id, sa.func.max(Dispositivo.plataforma), only=only)

    latest = sa.select(sa.func.max(SourceDiagnostic.id)).group_by(SourceDiagnostic.usuario_id)
    if only is not None:
        latest = latest.where(SourceDiagnostic.usuario_id == only)
    diagnostics = {d.usuario_id: d for d in db.scalars(sa.select(SourceDiagnostic).where(SourceDiagnostic.id.in_(latest)))}

    rows = []
    for uid, u in accounts.items():
        acts, slept, diagnostic = workouts.get(uid, []), nights.get(uid, []), diagnostics.get(uid)
        sources = {origin for origin, _, _ in acts if origin in SOURCES} | {s for s, _, _, _ in slept if s in SOURCES}
        if diagnostic is not None:
            sources.add(diagnostic.fuente)
        stamps = [c for origin, _, c in acts if origin in SOURCES] + [u_ for _, _, u_, _ in slept]
        stamps += [connection.get(uid), diagnostic.creado if diagnostic else None]
        phone_last = max((s for s in stamps if s), default=None)
        last_tube = tube_upload.get(uid)
        tube = bool(last_tube and last_tube >= now - timedelta(days=USE_DAYS))
        manual_only = not sources and not last_tube and any(origin not in SOURCES for origin, _, _ in acts)
        days = [_day(d) for _, d, _ in acts] + [_day(garmin_workout.get(uid))]
        sleep_days = [_day(d) for _, d, _, _ in slept] + [_day(garmin_night.get(uid))]
        platform = "apple" if "apple" in sources else "hc" if "hc" in sources else None
        version = str(diagnostic.datos.get("app") or "") if diagnostic else ""
        rows.append({
            "id": uid, "name": " ".join(filter(None, (u.nombre, u.apellido))) or u.apodo or "", "email": u.correo,
            "handle": u.usuario or "", "signup": u.creado.date().isoformat(), "seen": _day(seen.get(uid)),
            "apple": "apple" in sources, "hc": "hc" in sources, "tube": tube, "manual_only": manual_only,
            "stopped": bool(sources and phone_last and phone_last < now - timedelta(days=STOPPED_DAYS)),
            "last_workout": max((d for d in days if d), default=None), "last_night": max((d for d in sleep_days if d), default=None),
            "nights": sum(n for _, _, _, n in slept), "platform": platform, "device": devices.get(uid), "version": version,
            "plan": uid in with_plan, "error": str(diagnostic.datos.get("error") or "") if diagnostic else ""})
    rows.sort(key=lambda r: (r["seen"] or "", r["signup"], r["id"]), reverse=True)
    return rows


def daily_actives(db: Session, today: date, ids: set[int]) -> dict[date, set[int]]:
    """Who opened the app each day of the chart window."""
    days: dict[date, set[int]] = {}
    for uid, day in db.execute(sa.select(UsoDiario.usuario_id, UsoDiario.dia).where(
            UsoDiario.evento == "abrir", UsoDiario.dia >= today - timedelta(days=CHART_DAYS - 1), UsoDiario.dia <= today)):
        if uid in ids:
            days.setdefault(day, set()).add(uid)
    return days


def overview(db: Session, today: date, now: datetime) -> dict:
    rows = people(db, now)
    actives = daily_actives(db, today, {r["id"] for r in rows})

    def active(window: int) -> int:
        return len(set().union(*(actives.get(today - timedelta(days=k), set()) for k in range(window))))

    monday = (today - timedelta(days=today.weekday())).isoformat()
    counts = [len(actives.get(today - timedelta(days=k), ())) for k in reversed(range(CHART_DAYS))]
    top = max(counts, default=0)
    bars = [{"day": (today - timedelta(days=CHART_DAYS - 1 - i)).isoformat(), "n": n,
             "height": round(CHART_HEIGHT * n / top, 1) if top else 0} for i, n in enumerate(counts)]
    ids = {r["id"] for r in rows}
    return {
        "retention": admin_panel_health.retention(rows, actives, today),
        "features": admin_panel_health.feature_use(db, today, ids),
        "health": admin_panel_health.health(db, rows, today, now),
        "figures": {"accounts": len(rows), "today": active(1), "d7": active(7), "d30": active(30),
                    "new_week": sum(r["signup"] >= monday for r in rows)},
        "bars": bars, "top": top,
        "sources": {k: sum(r[k] for r in rows) for k in ("apple", "hc", "tube", "manual_only")},
        "stopped": [r for r in rows if r["stopped"]], "people": rows,
    }


def recent_activities(db: Session, user_id: int) -> list[dict]:
    """The last activities as origin, date and type: no names, notes, distances or routes."""
    out = [{"origin": o, "day": d.isoformat(), "kind": k} for o, d, k in db.execute(
        sa.select(ActividadManual.origen, ActividadManual.fecha, ActividadManual.tipo)
        .where(ActividadManual.usuario_id == user_id, ActividadManual.oculta.is_(False))
        .order_by(ActividadManual.fecha.desc(), ActividadManual.id.desc()).limit(CARD_ACTIVITIES))]
    started = DatoGarmin.contenido["startTimeLocal"].as_string()
    for start, kind in db.execute(sa.select(started, DatoGarmin.contenido[("activityType", "typeKey")].as_string())
                                  .where(DatoGarmin.usuario_id == user_id, DatoGarmin.tipo == "actividad")
                                  .order_by(started.desc()).limit(CARD_ACTIVITIES)):
        out.append({"origin": "garmin", "day": _day(start) or "", "kind": kind or ""})
    out.sort(key=lambda a: a["day"], reverse=True)
    return out[:CARD_ACTIVITIES]


def _clock(request: Request, db: Session, admin: Usuario) -> tuple[date, datetime]:
    """The admin's local day and the naive UTC instant the tables use."""
    now = request.app.state.reloj()
    if now.tzinfo is not None:
        now = now.astimezone(timezone.utc).replace(tzinfo=None)
    return hora.hoy_de(request.app.state.reloj, crudo_de(db, admin)), now


@router.get("/admin/panel")
def panel_page(request: Request, usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    admin = admin_de(usuario, settings)
    today, now = _clock(request, db, admin)
    return render(request, "admin_panel.html", atleta=admin, pref="", r=overview(db, today, now), chart_height=CHART_HEIGHT)


@router.get("/admin/panel/{ident}")
def person_page(ident: int, request: Request, usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    admin = admin_de(usuario, settings)
    _, now = _clock(request, db, admin)
    rows = people(db, now, only=ident)
    if not rows:
        raise HTTPException(404)
    return render(request, "admin_person.html", atleta=admin, pref="", p=rows[0], diagnostics=store.diagnostic_lines(db, ident),
                  activities=recent_activities(db, ident))
