"""The distance unit of the account (`usuarios.unidades`): km unless the person picks miles in Settings."""
from fastapi import APIRouter, Depends
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from dashboard import unidades

from .deps import actual, formulario, get_db

router = APIRouter()


def de_cuenta(usuario) -> str:
    """The unit the person sees: their choice, or km when they never had one."""
    return unidades.normalize(usuario.unidades)


@router.post("/unidades")
def unidades_post(form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    nueva = str(form.get("unidades", ""))
    if nueva in unidades.UNITS:
        usuario.unidades = nueva
        db.commit()
        return RedirectResponse("/ajustes?ok=unidades", 303)
    return RedirectResponse("/ajustes", 303)
