"""`POST /api/zona`: la zona horaria sigue al teléfono. El JS manda la del dispositivo cuando difiere de `ui.zona`; aquí se valida,
se guarda en `perfil.zona_horaria` (solo de quien manda) y se contesta el aviso de una vez («Cambiamos tu hora a Madrid»)."""
import copy
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse

from . import ajustes_web as aw
from . import cambios, hora
from .deps import actual, formulario, get_db

router = APIRouter()


def lugar_de(zona: str) -> str:
    """`Europe/Madrid` -> «Madrid»; `America/Argentina/Buenos_Aires` -> «Buenos Aires»."""
    return zona.rsplit("/", 1)[-1].replace("_", " ")


@router.post("/api/zona")
def cambiar_zona(request: Request, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    if usuario is None:
        raise HTTPException(401)
    zona = str(form.get("zona", "")).strip()
    try:
        ZoneInfo(zona)
    except Exception:   # noqa: BLE001 - nombre inválido
        raise HTTPException(400, "zona inválida") from None
    crudo = aw.crudo_de(db, usuario)
    if crudo is None or zona == hora.zona_de(crudo):   # sin ajustes guardados no hay nada que cambiar
        return Response(status_code=204)
    nuevo = copy.deepcopy(crudo)
    nuevo.setdefault("perfil", {})["zona_horaria"] = zona
    cambios.aplicar_cambio(db, usuario, usuario, cambios.via_de(usuario, usuario), "Ajustes: cambió la zona horaria", {"ajustes": nuevo})
    texto = request.state.t("sitio.zona_cambiada", lugar=lugar_de(zona))
    return JSONResponse({"texto": texto})
