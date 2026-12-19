"""Terms of use: the public page `/reglas` and the one-time acceptance for people who already have an account."""
from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from . import oauth, reglas_uso
from .deps import actual, formulario, get_db, render

router = APIRouter()


@router.get("/reglas")
def reglas(request: Request, usuario=Depends(actual)):
    return render(request, "reglas.html", version=reglas_uso.VERSION)


@router.get("/reglas/aceptar")
def aceptar_form(request: Request, siguiente: str = "/", usuario=Depends(actual)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    if not reglas_uso.pendiente(request.app.state.settings, usuario):
        return RedirectResponse(oauth.ruta_relativa(siguiente), 303)
    return render(request, "reglas_aceptar.html", siguiente=oauth.ruta_relativa(siguiente), error=request.query_params.get("error"))


@router.post("/reglas/aceptar")
def aceptar(form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    siguiente = oauth.ruta_relativa(str(form.get("siguiente", "/")))
    if form.get("acepto") != "on":   # without the box nothing is saved and the screen comes back
        return RedirectResponse("/reglas/aceptar?error=1&siguiente=" + siguiente, 303)
    reglas_uso.aceptar(db, usuario)
    return RedirectResponse(siguiente, 303)
