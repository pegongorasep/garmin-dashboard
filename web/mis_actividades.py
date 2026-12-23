"""My activities: the person's full activity list, paged by whole days (`dashboard/construir/actividades.pagina_actividades`).

The owner (and their coach) see everything, whatever is shared with groups; same privacy rules as the data.json.
"""
import logging
import re
from datetime import date, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from dashboard import build
from dashboard.ajustes import ConfigError

from . import calculo
from .deps import actual, get_db
from .modelos import Usuario
from .permisos import puede_ver

log = logging.getLogger("web.mis_actividades")
router = APIRouter()


def _valid_date(text: str | None) -> str | None:
    if not text or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return None
    try:
        date.fromisoformat(text)
    except ValueError:
        return None
    return text


def _page(request: Request, db: Session, viewer: Usuario | None, athlete_id: int | None, tipo: str | None, antes: str | None):
    if viewer is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401)
    athlete_id = viewer.id if athlete_id is None else athlete_id
    if not puede_ver(db, viewer, athlete_id):
        raise HTTPException(404)
    tipo = tipo if tipo in build.ACTIVITY_FILTERS else "todas"
    now = request.app.state.reloj().astimezone(timezone.utc).replace(tzinfo=None)
    try:
        return JSONResponse(calculo.pagina_de_actividades(db, db.get(Usuario, athlete_id), tipo, _valid_date(antes),
                                                          ahora_utc=now, idioma=request.state.idioma))
    except calculo.SinConfig:
        return JSONResponse({"items": [], "siguiente": None, "meses": []})
    except ConfigError as error:
        log.error("config inválida de %s: %s", athlete_id, error)
        return JSONResponse({"error": "Tus ajustes no son válidos."}, status_code=500)
    except calculo.DataInvalido:
        return JSONResponse({"error": "No se pudo preparar tu información."}, status_code=500)


@router.get("/api/actividades")
def my_activities(request: Request, tipo: str | None = None, antes: str | None = None, usuario=Depends(actual), db: Session = Depends(get_db)):
    return _page(request, db, usuario, None, tipo, antes)


@router.get("/a/{atleta_id}/api/actividades")
def athlete_activities(request: Request, atleta_id: int, tipo: str | None = None, antes: str | None = None, usuario=Depends(actual),
                       db: Session = Depends(get_db)):
    return _page(request, db, usuario, atleta_id, tipo, antes)
