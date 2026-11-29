"""/notificaciones: activar o quitar los avisos en este dispositivo, elegir de qué y mandarse una de prueba (N1). Rutas.

Solo la cuenta propia (no hay versión `/a/<id>` para el coach). La suscripción queda ligada a la sesión con la que se hizo."""
import time

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from dashboard import i18n

from . import auth, push
from .deps import actual, formulario, get_db, render, settings
from .modelos import NotificacionApagada, SuscripcionPush

router = APIRouter()

ESPERA_PRUEBA_S = 30


def _apagados(db: Session, uid: int) -> set[str]:
    return set(db.scalars(select(NotificacionApagada.tipo).where(NotificacionApagada.usuario_id == uid)))


@router.get("/notificaciones")
def ver(request: Request, usuario=Depends(actual), db: Session = Depends(get_db), cfg=Depends(settings)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    apagados = _apagados(db, usuario.id)
    n = db.scalar(select(SuscripcionPush.id).where(SuscripcionPush.usuario_id == usuario.id).limit(1))
    return render(request, "notificaciones.html", atleta=usuario, pref="", clave_publica=push.clave_publica(cfg), tipos=push.TIPOS,
                  prendidos={t: t not in apagados for t in push.TIPOS}, hay_dispositivos=n is not None,
                  ok=request.query_params.get("ok"), error=request.query_params.get("error"))


@router.post("/notificaciones/tipos")
async def tipos(request: Request, usuario=Depends(actual), db: Session = Depends(get_db)):
    """Los interruptores: lo marcado queda prendido, lo demás se apaga (sin fila = prendido)."""
    form = await formulario(request)
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    db.execute(delete(NotificacionApagada).where(NotificacionApagada.usuario_id == usuario.id))
    for t in push.TIPOS:
        if form.get(t) != "1":
            db.add(NotificacionApagada(usuario_id=usuario.id, tipo=t))
    db.commit()
    return RedirectResponse("/notificaciones?ok=tipos", 303)


@router.post("/notificaciones/suscribir")
async def suscribir(request: Request, usuario=Depends(actual), db: Session = Depends(get_db)):
    form = await formulario(request)
    if usuario is None:
        raise HTTPException(401)
    try:
        push.suscribir(db, usuario.id, auth.hash_token(request.cookies.get(auth.COOKIE_SESION, "")),
                       str(form.get("endpoint", "")), str(form.get("p256dh", "")), str(form.get("auth", "")))
    except ValueError:
        raise HTTPException(422, "Suscripción inválida") from None
    return JSONResponse({"ok": True})


@router.post("/notificaciones/estado")
async def estado(request: Request, usuario=Depends(actual), db: Session = Depends(get_db)):
    """¿Este endpoint ya es mío? Si lo es, queda ligado a la sesión en curso (la de antes pudo vencer). (La página decide entre «Activar» y «Desactivar aquí»)."""
    form = await formulario(request)
    if usuario is None:
        raise HTTPException(401)
    sesion = auth.hash_token(request.cookies.get(auth.COOKIE_SESION, ""))
    return JSONResponse({"activa": push.religar(db, usuario.id, sesion, str(form.get("endpoint", "")))})


@router.post("/notificaciones/baja")
async def baja(request: Request, usuario=Depends(actual), db: Session = Depends(get_db)):
    form = await formulario(request)
    if usuario is None:
        raise HTTPException(401)
    push.quitar(db, usuario.id, str(form.get("endpoint", "")))
    return JSONResponse({"ok": True})


@router.post("/notificaciones/prueba")
async def prueba(request: Request, usuario=Depends(actual), db: Session = Depends(get_db), cfg=Depends(settings)):
    """Una de prueba, solo a los dispositivos de esta persona; una cada 30 s."""
    await formulario(request)
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    ultimo = request.app.state.push_prueba
    ahora = time.monotonic()
    if ahora - ultimo.get(usuario.id, -ESPERA_PRUEBA_S) < ESPERA_PRUEBA_S:
        return RedirectResponse("/notificaciones?error=espera", 303)
    ultimo[usuario.id] = ahora
    n = await run_in_threadpool(push.notificar, db, cfg, usuario, "prueba", lambda idioma: (i18n.t("notif.prueba_t", idioma), i18n.t("notif.prueba_x", idioma)), "/notificaciones", "prueba",
                       mandar=request.app.state.mandar_push)
    return RedirectResponse("/notificaciones?" + ("ok=prueba" if n else "error=prueba"), 303)
