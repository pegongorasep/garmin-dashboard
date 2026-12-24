"""POST /api/app/actividades and /api/app/sueno: the phone apps upload activities, sleep and HRV (web/sources/standard.py).
Same auth, size limit and rate limit as the GPS outing upload; writes of one sender already go one at a time (`_UnoALaVez`)."""
import json
import logging
import secrets
import threading
import time
from datetime import timezone

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select

from dashboard.metricas import noches

from .. import auth, avisos, tube_farewell
from ..app_nativa import _dueno, _error, _sin_sesion, permite_cuenta
from ..deps import cuerpo, get_db
from ..modelos import ConexionFuente, ahora
from . import config, dedupe, standard, store

router = APIRouter()

MAX_BYTES = 8 * 1024 * 1024
# Every upload answer carries `fuentes` (web/sources/config.py) and, for old apps, its `releer` at the top level too.
RESCAN_ID, RESCAN_DAYS = config.RESCAN_ID, config.RESCAN_DAYS


log = logging.getLogger(__name__)
HEADER = "X-Ahi-Conexion"


def _conexion(db, header: str | None):
    """The active connection row for a header key, or None (also for an empty header)."""
    if not header:
        return None
    c = db.scalar(select(ConexionFuente).where(ConexionFuente.key_hash == auth.hash_token(header)))
    return c if c is not None and c.revoked_at is None else None


@router.post("/api/app/conexion")
def crear_conexion(request: Request, db=Depends(get_db)):
    """Creates a Health connection key for the session's account. The key is returned once; only its hash is kept."""
    u = _dueno(request, db)
    if u is None:
        return _sin_sesion()
    key = secrets.token_urlsafe(32)
    db.add(ConexionFuente(usuario_id=u.id, key_hash=auth.hash_token(key)))
    db.commit()
    return {"conexion": key}


@router.post("/api/app/conexion/revocar")
def revocar_conexion(request: Request, db=Depends(get_db)):
    """Revokes the key in the header, only if it belongs to the session's account. Idempotent."""
    u = _dueno(request, db)
    if u is None:
        return _sin_sesion()
    key = request.headers.get(HEADER)
    if key:
        c = db.scalar(select(ConexionFuente).where(ConexionFuente.key_hash == auth.hash_token(key),
                                                   ConexionFuente.usuario_id == u.id))
        if c is not None and c.revoked_at is None:
            c.revoked_at = ahora()
            db.commit()
    return {"ok": True}


def _receive(request: Request, db):
    """Session, connection key, rate and size limits and JSON of an upload: (user, body, None) or (None, None, error)."""
    u = _dueno(request, db)
    if u is None:
        return None, None, _sin_sesion()
    key = request.headers.get(HEADER)
    if key is None:
        log.warning("upload without %s (old app version)", HEADER)
    else:
        c = _conexion(db, key)
        if c is None or c.usuario_id != u.id:
            return None, None, JSONResponse({"error": "otra_cuenta"}, status_code=409)
        c.last_used_at = ahora()
        db.commit()
    if not permite_cuenta(request, u):
        return None, None, _error(429)
    if int(request.headers.get("content-length") or 0) > MAX_BYTES:
        return None, None, _error(413)
    raw = cuerpo(request)
    if len(raw) > MAX_BYTES:
        return None, None, _error(413)
    try:
        body = json.loads(raw or b"{}")
    except (ValueError, RecursionError):   # RecursionError: absurdly nested JSON
        return None, None, _error()
    return u, body, None


NEW_PER_DAY = 300   # new activities one account may add in 24 h (a first sync brings months of history; nobody needs more)


class NewActivityBudget:
    """New activities added per account in the last 24 h. In memory: there is one instance, and the point is to stop one
    account from filling the database, not to keep an exact ledger."""

    def __init__(self, window: int = 86400):
        self.window = window
        self._lock = threading.Lock()
        self._added: dict[int, list[tuple[float, int]]] = {}

    def spent(self, user_id: int, now: float | None = None) -> int:
        now = time.monotonic() if now is None else now
        with self._lock:
            recent = [(t, n) for t, n in self._added.get(user_id, ()) if t > now - self.window]
            if recent:
                self._added[user_id] = recent
            else:
                self._added.pop(user_id, None)
            return sum(n for _, n in recent)

    def add(self, user_id: int, count: int, now: float | None = None) -> None:
        if count > 0:
            with self._lock:
                self._added.setdefault(user_id, []).append((time.monotonic() if now is None else now, count))


@router.post("/api/app/actividades")
def upload(request: Request, db=Depends(get_db)):
    u, body, failed = _receive(request, db)
    if failed is not None:
        return failed
    budget = request.app.state.__dict__.setdefault("new_activity_budget", NewActivityBudget())
    if budget.spent(u.id) >= NEW_PER_DAY:
        return _error(429)   # the app keeps what it has and tries again later
    try:
        v = standard.upload(body, request.app.state.reloj().astimezone(timezone.utc).replace(tzinfo=None))
    except standard.SourceError as e:
        return JSONResponse({"error": str(e)}, status_code=422)
    source = v["fuente"]
    counts = {"nuevas": 0, "actualizadas": 0, "iguales": 0}
    fresh, corrected = [], []   # `corrected`: [(id, class, km)] updated or deleted in this batch, so their chat lines follow them
    for a in v["actividades"]:
        result = store.upsert_activity(db, u.id, source, a)
        if result == "updated" and (row := store.find(db, u.id, source, a["id"])) is not None:
            corrected.append((row.id, row.tipo, (row.distancia_m or 0) / 1000))
        counts[{"new": "nuevas", "updated": "actualizadas", "same": "iguales"}[result]] += 1
        if result == "new":
            fresh.append(store.find(db, u.id, source, a["id"]))
    budget.add(u.id, counts["nuevas"])
    corrected += [(row.id, None, None) for sid in v["borradas"] if (row := store.find(db, u.id, source, sid)) is not None]
    deleted = store.delete_activities(db, u.id, source, v["borradas"])
    store.upsert_resting(db, u.id, source, v["reposo"])
    if v["diagnostico"]:
        store.add_diagnostic(db, u.id, source, v["diagnostico"] | {"recibido": ahora().isoformat(timespec="seconds")})
    db.commit()
    dedupe.hide_duplicates(db, u.id)   # before the notices: a hidden new row must not notify
    news = [{"clave": f"m{f.id}", "fecha": f.fecha, "clase": f.tipo, "km": f.distancia_m / 1000}
            for f in fresh if f is not None and not f.oculta and f.distancia_m and f.tipo in ("correr", "caminar")]
    for ident, clase, km in corrected:
        avisos.actividad_corregida(db, u, f"m{ident}", clase, km)
    if news:
        avisos.avisar_actividad(db, request, u, news)
    # Visible new runs/walks of this batch: the app shows its own «your run arrived» notice for each.
    notice = [{"tipo": n["clase"], "km": round(n["km"], 1)} for n in news]
    if request.headers.get(HEADER) and v["actividades"]:   # only once workouts really arrive from the phone: nobody is left without runs
        tube_farewell.release(request, db, u)
    return {**counts, "borradas": deleted, "reposo": len(v["reposo"]), "avisar": notice,
            **_orders(u)}


def _orders(u) -> dict:
    fuentes = config.fuentes(config.account_counters(u))
    return {"releer": fuentes["releer"], "fuentes": fuentes}


@router.post("/api/app/sueno")
def upload_sleep(request: Request, db=Depends(get_db)):
    """Sleep intervals and HRV samples of a whole window; Python builds the nights (docs/PLAN_SUENO.md)."""
    u, body, failed = _receive(request, db)
    if failed is not None:
        return failed
    try:
        v = standard.sleep_upload(body, request.app.state.reloj().astimezone(timezone.utc).replace(tzinfo=None))
    except standard.SourceError as e:
        return JSONResponse({"error": str(e)}, status_code=422)
    rows = noches.nights(v["sueno"], v["vfc"], v["zona"], v["desde"])
    saved = store.upsert_nights(db, u.id, v["fuente"], rows, v["vfc_tipo"], bool(v["sueno"]), bool(v["vfc"]))
    db.commit()
    return {"noches": saved, **_orders(u)}
