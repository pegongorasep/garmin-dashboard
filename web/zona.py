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
    # sin ajustes guardados, o misma hora (Mérida y Ciudad de México): no hay nada que cambiar ni avisar
    if crudo is None or zona == hora.zona_de(crudo) or hora.misma_hora(zona, hora.zona_de(crudo), request.app.state.reloj()):
        return Response(status_code=204)
    nuevo = copy.deepcopy(crudo)
    nuevo.setdefault("perfil", {})["zona_horaria"] = zona
    cambios.aplicar_cambio(db, usuario, usuario, cambios.via_de(usuario, usuario), "Ajustes: cambió la zona horaria", {"ajustes": nuevo})
    texto = request.state.t("sitio.zona_cambiada", lugar=lugar_de(zona))
    return JSONResponse({"texto": texto})
