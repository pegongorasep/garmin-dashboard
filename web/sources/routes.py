"""POST /api/app/actividades: the phone apps upload activities in the standard format (web/sources/standard.py).
Same auth, size limit and rate limit as the GPS outing upload; writes of one sender already go one at a time (`_UnoALaVez`)."""
import json
from datetime import timezone

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from .. import avisos
from ..app_nativa import _dueno, _error, _permite, _sin_sesion
from ..deps import cuerpo, get_db
from ..modelos import ahora
from . import dedupe, standard, store

router = APIRouter()

MAX_BYTES = 8 * 1024 * 1024


@router.post("/api/app/actividades")
def upload(request: Request, db=Depends(get_db)):
    u = _dueno(request, db)
    if u is None:
        return _sin_sesion()
    if not _permite(request):
        return _error(429)
    if int(request.headers.get("content-length") or 0) > MAX_BYTES:
        return _error(413)
    raw = cuerpo(request)
    if len(raw) > MAX_BYTES:
        return _error(413)
    try:
        body = json.loads(raw or b"{}")
    except ValueError:
        return _error()
    try:
        v = standard.upload(body, request.app.state.reloj().astimezone(timezone.utc).replace(tzinfo=None))
    except standard.SourceError as e:
        return JSONResponse({"error": str(e)}, status_code=422)
    source = v["fuente"]
    counts = {"nuevas": 0, "actualizadas": 0, "iguales": 0}
    fresh = []
    for a in v["actividades"]:
        result = store.upsert_activity(db, u.id, source, a)
        counts[{"new": "nuevas", "updated": "actualizadas", "same": "iguales"}[result]] += 1
        if result == "new":
            fresh.append(store.find(db, u.id, source, a["id"]))
    deleted = store.delete_activities(db, u.id, source, v["borradas"])
    store.upsert_resting(db, u.id, source, v["reposo"])
    if v["diagnostico"]:
        store.add_diagnostic(db, u.id, source, v["diagnostico"] | {"recibido": ahora().isoformat(timespec="seconds")})
    db.commit()
    dedupe.hide_duplicates(db, u.id)   # before the notices: a hidden new row must not notify
    news = [{"clave": f"m{f.id}", "fecha": f.fecha, "clase": f.tipo, "km": f.distancia_m / 1000}
            for f in fresh if f is not None and not f.oculta and f.distancia_m and f.tipo in ("correr", "caminar")]
    if news:
        avisos.avisar_actividad(db, request, u, news)
    # Visible new runs/walks of this batch: the app shows its own «your run arrived» notice for each.
    notice = [{"tipo": n["clase"], "km": round(n["km"], 1)} for n in news]
    return {**counts, "borradas": deleted, "reposo": len(v["reposo"]), "avisar": notice}
