"""The distance unit of the account (`usuarios.unidades`): km or miles. Set from the phone's region on the first profile save."""
from fastapi import APIRouter, Depends
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from dashboard import unidades

from .deps import actual, formulario, get_db

router = APIRouter()

UNITS_SETTING_VISIBLE = False   # flip to True once the site paints miles (U3); until then the selector would change nothing


def de_cuenta(usuario) -> str:
    """The unit the person sees: their choice, or km when they never had one."""
    return unidades.normalize(usuario.unidades)


def fijar_si_falta(usuario, accept_language) -> None:
    """New account: pick the unit from the Accept-Language region (the caller commits)."""
    if usuario.unidades is None:
        usuario.unidades = unidades.unit_from_locale(accept_language)


@router.post("/unidades")
def unidades_post(form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    nueva = str(form.get("unidades", ""))
    if nueva in unidades.UNITS:
        usuario.unidades = nueva
        db.commit()
    return RedirectResponse("/ajustes", 303)
