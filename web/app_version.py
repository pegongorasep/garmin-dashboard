"""In-app update prompt. `web/versiones_app.json` (edited by `scripts/version_app.py`, ships with the web deploy) says, per
platform, the latest published build and how hard to push it; the native apps ask `GET /api/app/version` (docs/CONTRATO_APP.md)."""
import json
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse

from .deps import settings as get_settings

ARCHIVO = Path(__file__).with_name("versiones_app.json")
PLATAFORMAS = ("ios", "android")
MODOS = ("nada", "opcional", "obligatorio")
URL_ANDROID = "https://play.google.com/store/apps/details?id=com.ahilallevas.app"

router = APIRouter()


@lru_cache(maxsize=1)
def cargar() -> dict:
    """Loaded once at startup; a bad or missing file means «nada» everywhere (never blocks anybody)."""
    try:
        datos = json.loads(ARCHIVO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        datos = {}
    salida = {}
    for p in PLATAFORMAS:
        v = datos.get(p) if isinstance(datos, dict) else None
        v = v if isinstance(v, dict) else {}
        build = v.get("build")
        salida[p] = {"build": build if isinstance(build, int) and build >= 0 else 0,
                     "modo": v.get("modo") if v.get("modo") in MODOS else "nada"}
    return salida


def store_links() -> list[dict]:
    """Public store pages to offer on the web: `tiendas` in versiones_app.json ({"ios": url, "android": url}), only what is live."""
    try:
        stores = json.loads(ARCHIVO.read_text(encoding="utf-8")).get("tiendas") or {}
    except (OSError, ValueError, AttributeError):
        return []
    return [{"id": p, "url": stores[p]} for p in PLATAFORMAS if str(stores.get(p) or "").startswith("https://")]


def url_de(plataforma: str, settings) -> str:
    if plataforma == "android":
        return URL_ANDROID
    return f"https://apps.apple.com/app/id{settings.ios_app_store_id}" if settings.ios_app_store_id else ""


def accion_de(modo: str, ultimo: int, build: int) -> str:
    """What the app must do: nothing when it is up to date or the mode is `nada`."""
    if modo not in ("opcional", "obligatorio") or build >= ultimo:
        return "nada"
    return modo


@router.get("/api/app/version")
def version(plataforma: str = "", build: str = "", settings=Depends(get_settings)):
    """Public. Unknown platform or bad build: 400."""
    if plataforma not in PLATAFORMAS or not build.isdigit() or len(build) > 9:
        raise HTTPException(400, "plataforma o build inválidos")
    v = cargar()[plataforma]
    from .sources import routes as sources   # here: the apps learn of a re-read on launch, with nothing to upload (docs/PLAN_PAUSAS.md)
    return JSONResponse({"accion": accion_de(v["modo"], v["build"], int(build)), "build": v["build"], "url": url_de(plataforma, settings),
                         "releer": {"id": sources.RESCAN_ID, "dias": sources.RESCAN_DAYS}},
                        headers={"Cache-Control": "public, max-age=60"})
