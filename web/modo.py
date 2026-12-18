"""Modo sencillo: cómo usa la persona la web (`usuarios.uso`) y el tamaño de su letra (`usuarios.letra`).

`uso == "sencillo"` = solo caminar con amigos; cualquier otro valor (None, «cuerpo») = completo. La primera vez
(`?primera=1`, desde /perfil) el orden es: modo -> (si sencillo) letra -> instalar la app. Desde el ☰ se regresa a Inicio.
"""
from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from .deps import actual, formulario, get_db, render

router = APIRouter()

LETRAS = ("normal", "grande", "muy_grande")
INSTALAR = "/instalar?siguiente=/"


def es_sencillo(usuario) -> bool:
    return (usuario.uso or "") == "sencillo"


def letra_valida(valor) -> str | None:
    """Lo que se guarda: `grande`, `muy_grande` o None (normal, y todo lo raro)."""
    return valor if valor in ("grande", "muy_grande") else None


def _primera(valor) -> bool:
    return str(valor or "") == "1"


@router.get("/modo")
def modo_get(request: Request, usuario=Depends(actual)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    return render(request, "modo.html", atleta=usuario, pref="", primera=_primera(request.query_params.get("primera")),
                  sencillo=es_sencillo(usuario))


@router.post("/modo")
def modo_post(form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    sencillo = form.get("uso") == "sencillo"   # lo raro cae a completo
    usuario.uso = "sencillo" if sencillo else (None if usuario.uso == "sencillo" else usuario.uso)
    db.commit()
    primera = _primera(form.get("primera"))
    if sencillo and primera:
        return RedirectResponse("/letra?primera=1", 303)
    return RedirectResponse(INSTALAR if primera else "/", 303)


@router.get("/letra")
def letra_get(request: Request, usuario=Depends(actual)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    primera = _primera(request.query_params.get("primera"))
    volver = "ajustes" if request.query_params.get("volver") == "ajustes" else ""   # el renglón de Ajustes regresa ahí
    elegida = usuario.letra if usuario.letra in LETRAS else ("grande" if primera else "normal")   # de entrada, Grande
    return render(request, "letra.html", atleta=usuario, pref="", primera=primera, elegida=elegida, letras=LETRAS, volver=volver)


@router.post("/letra")
def letra_post(form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    usuario.letra = letra_valida(form.get("letra"))
    db.commit()
    if form.get("volver") == "ajustes":
        return RedirectResponse("/ajustes", 303)
    return RedirectResponse(INSTALAR if _primera(form.get("primera")) else "/", 303)
