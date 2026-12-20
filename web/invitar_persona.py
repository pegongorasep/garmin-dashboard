"""Invite to a group by searching a person (docs/PLAN_USUARIOS.md U3): send, list mine, accept, decline. Logic: `invitaciones_persona.py`.

- `POST /api/grupos/{gid}/invitar-persona` (`usuario` = exact @username from the search): any member; answers `{estado: "enviada"}` also when
  nothing was created (duplicate pending, declined in the last 30 days), so a decline is never revealed to the inviter.
- `GET /api/invitaciones`: pending invitations for the person (the card on top of Grupos; Python decides, the JS only paints).
- `POST /api/invitaciones/{id}/aceptar|rechazar`: accepting joins with the same rules as the link (`grupos.unir`); declining is silent.
  With the form field `json=1` they answer JSON (the SPA); without it, a redirect (the plain /grupos page).
"""
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy.orm import Session

from . import avisos, grupos, invitaciones_persona as inv_p, permisos
from .deps import actual, formulario, get_db, settings as get_settings
from .modelos import Grupo, InvitacionPersona, Usuario

router = APIRouter()
_ESTADO_HTTP = {"enviada": 200, "no_encontrada": 404, "ya_miembro": 409, "lleno": 409, "limite": 429}


@router.post("/api/grupos/{gid}/invitar-persona")
def invitar(gid: int, request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401)
    p = grupos.propio(request, usuario, db, gid)   # the same people who can create the link: any member
    if p is None:
        return JSONResponse({"error": "No encontrado."}, status_code=404)
    grupo = p[0]
    codigo, inv = inv_p.enviar(db, usuario, grupo, str(form.get("usuario", "")),
                               cerrado_a=grupos._cerrado_a, lleno=len(grupos.miembros_de(db, gid)) >= grupos.MAX_MIEMBROS)
    db.commit()
    if inv is not None:
        invitado = db.get(Usuario, inv.para_id)
        avisos.invitacion_grupo(db, settings, invitado, usuario, grupo, inv.id, request.app.state.mandar_push)
    return JSONResponse({"estado": codigo}, status_code=_ESTADO_HTTP[codigo])


@router.get("/api/invitaciones")
def lista(usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401)
    out = inv_p.pendientes_de(db, usuario)
    db.commit()   # keeps the «vencida» marks
    return {"invitaciones": out}


def _fin(form, estado: str, extra: dict | None = None, status: int = 200):
    if form.get("json") == "1":
        return JSONResponse({"estado": estado, **(extra or {})}, status_code=status)
    return RedirectResponse("/grupos" if status == 200 else "/grupos?invitacion=" + estado, 303)


@router.post("/api/invitaciones/{inv_id}/aceptar")
def aceptar(inv_id: int, request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401)
    inv = inv_p.propia_pendiente(db, usuario, inv_id)
    grupo = db.get(Grupo, inv.grupo_id) if inv is not None else None
    if inv is None or grupo is None or grupos._cerrado_a(db, usuario, grupo):
        db.commit()
        return _fin(form, "no_disponible", status=404)
    if permisos.es_miembro(db, usuario, grupo.id):
        inv_p.responder(db, inv, "aceptada")
        db.commit()
        return _fin(form, "aceptada", {"grupo_id": grupo.id})
    problema = grupos.unir(request, db, usuario, grupo)   # same rules as the link; commits on success
    if problema:
        db.rollback()
        return _fin(form, problema, status=403 if problema != "nombre" else 409)
    inv_p.responder(db, db.get(InvitacionPersona, inv_id), "aceptada")
    db.commit()
    return _fin(form, "aceptada", {"grupo_id": grupo.id})


@router.post("/api/invitaciones/{inv_id}/rechazar")
def rechazar(inv_id: int, request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401)
    inv = inv_p.propia_pendiente(db, usuario, inv_id)
    if inv is None:
        db.commit()
        return _fin(form, "no_disponible", status=404)
    inv_p.responder(db, inv, "rechazada")   # silent: nothing goes to the inviter
    db.commit()
    return _fin(form, "rechazada")
