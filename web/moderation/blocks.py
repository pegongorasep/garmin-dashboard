"""POST /api/bloqueos (block a person) and the unblock routes. Blocking hides everything of that person from you and everything of
yours from them (`hidden.hidden_for`); the blocked person is never told. Blocking needs someone you can see (404 otherwise);
unblocking is only ever your own block. Unblocking from Ajustes (`/ajustes/bloqueos/<id>/quitar`)."""
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from dashboard import i18n

from .. import grupos, permisos
from ..deps import actual, formulario, get_db
from ..modelos import Bloqueo, Usuario

router = APIRouter()


def blocked_by(db: Session, user_id: int) -> list[Usuario]:
    """The people `user_id` blocked (own blocks only), oldest first: the list in Ajustes."""
    return list(db.scalars(select(Usuario).join(Bloqueo, Bloqueo.bloqueado_id == Usuario.id)
                           .where(Bloqueo.bloqueador_id == user_id, Usuario.borrado.is_(None)).order_by(Bloqueo.id)))


def _err(request: Request, clave: str, status: int):
    return JSONResponse({"error": i18n.t(f"mod.err.{clave}", request.state.idioma)}, status_code=status)


@router.post("/api/bloqueos")
def api_bloquear(request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401)
    try:
        uid = int(form.get("id", ""))
    except ValueError:
        return _err(request, "no_encontrado", 404)
    if uid == usuario.id:
        return _err(request, "propio_bloqueo", 400)
    ya = db.scalar(select(Bloqueo.id).where(Bloqueo.bloqueador_id == usuario.id, Bloqueo.bloqueado_id == uid))
    if ya is not None:   # idempotent
        return {"ok": True, "repetido": True}
    otro = db.get(Usuario, uid)
    if otro is None or otro.borrado is not None or not permisos.puede_ver_social(db, usuario, uid):
        return _err(request, "no_encontrado", 404)
    try:
        db.add(Bloqueo(bloqueador_id=usuario.id, bloqueado_id=uid))
        db.commit()
    except IntegrityError:   # the same block arrived twice at once
        db.rollback()
        return {"ok": True, "repetido": True}
    return {"ok": True, "repetido": False, "nombre": grupos.nombre_de(otro)}


@router.post("/ajustes/bloqueos/{uid}/quitar")
def quitar(uid: int, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    db.execute(delete(Bloqueo).where(Bloqueo.bloqueador_id == usuario.id, Bloqueo.bloqueado_id == uid))
    db.commit()
    return RedirectResponse("/ajustes?desbloqueado=1#bloqueos", 303)
