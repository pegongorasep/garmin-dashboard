"""@username routes: the live availability check used by /perfil, and the save helper the profile form calls."""
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import auth, usuario_nombre
from .deps import actual, get_db
from .modelos import Usuario

router = APIRouter()
CHEQUEOS_POR_MINUTO = 60


def estado(db: Session, u: Usuario, crudo: str) -> str:
    """`ok` (free), `igual` (already yours), `tomado` or `invalido`."""
    valor = usuario_nombre.normalizar(crudo)
    if not usuario_nombre.valido(valor):
        return "invalido"
    if valor == u.usuario:
        return "igual"
    return "ok" if usuario_nombre.libre(db, valor, u.id) else "tomado"


def cambiar(db: Session, u: Usuario, crudo: str) -> str:
    """Saves a new handle for `u` (commits). Returns `ok`, `igual`, `tomado` or `invalido`; the unique column decides races."""
    e = estado(db, u, crudo)
    if e != "ok":
        return e
    u.usuario = usuario_nombre.normalizar(crudo)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return "tomado"
    return "ok"


@router.get("/api/usuario/disponible")
def disponible(request: Request, u: str = "", usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401)
    limite = request.app.state.__dict__.setdefault("limite_usuario_disponible", auth.LimitePorIp(tope=CHEQUEOS_POR_MINUTO, ventana=60))
    if not limite.permite(f"u{usuario.id}"):
        return JSONResponse({"error": "Demasiadas consultas."}, status_code=429)
    return {"estado": estado(db, usuario, u[:60])}


@router.get("/api/usuario/sugerir")
def sugerir(request: Request, n: str = "", a: str = "", usuario=Depends(actual), db: Session = Depends(get_db)):
    """A free handle derived from the name typed so far («ramon.ancona», «ramon.ancona2»…); empty until there is a name."""
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401)
    limite = request.app.state.__dict__.setdefault("limite_usuario_disponible", auth.LimitePorIp(tope=CHEQUEOS_POR_MINUTO, ventana=60))
    if not limite.permite(f"u{usuario.id}"):
        return JSONResponse({"error": "Demasiadas consultas."}, status_code=429)
    if not usuario_nombre.base_de_nombre(n[:60], a[:60]):
        return {"usuario": ""}
    return {"usuario": usuario_nombre.generar(n[:60], a[:60], None, lambda c: not usuario_nombre.libre(db, c, usuario.id))}
