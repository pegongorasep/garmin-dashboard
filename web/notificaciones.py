"""/notificaciones: el interruptor de la cuenta, la suscripción de cada navegador, elegir de qué avisar y la de prueba (N1, R5). Rutas.

Solo la cuenta propia (no hay versión `/a/<id>` para el coach). El interruptor es de la cuenta (`usuarios.notificaciones`); no se
puede silenciar un solo dispositivo. La suscripción queda ligada a la sesión con la que se hizo."""
import time

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from dashboard import i18n

from . import auth, push
from .deps import actual, formulario, get_db, render, settings
from .modelos import NotificacionApagada

router = APIRouter()

ESPERA_PRUEBA_S = 30


def _apagados(db: Session, uid: int) -> set[str]:
    return set(db.scalars(select(NotificacionApagada.tipo).where(NotificacionApagada.usuario_id == uid)))


@router.get("/notificaciones")
def ver(request: Request, usuario=Depends(actual), db: Session = Depends(get_db), cfg=Depends(settings)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    apagados = _apagados(db, usuario.id)
    return render(request, "notificaciones.html", atleta=usuario, pref="", clave_publica=push.clave_publica(cfg), tipos=push.TIPOS,
                  prendidos={t: t not in apagados for t in push.TIPOS}, estado=push.estado(usuario),
                  ok=request.query_params.get("ok"), error=request.query_params.get("error"))


@router.post("/notificaciones/tipos")
def tipos(request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db)):
    """Los interruptores: lo marcado queda prendido, lo demás se apaga (sin fila = prendido)."""
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    db.execute(delete(NotificacionApagada).where(NotificacionApagada.usuario_id == usuario.id))
    for t in push.TIPOS:
        if form.get(t) != "1":
            db.add(NotificacionApagada(usuario_id=usuario.id, tipo=t))
    db.commit()
    return RedirectResponse("/notificaciones?ok=tipos", 303)


@router.post("/notificaciones/cuenta")
def cuenta(request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db)):
    """El interruptor «Notificaciones» de la cuenta. Apagar no borra ninguna suscripción: solo deja de mandarse."""
    json_pedido = "application/json" in request.headers.get("accept", "")
    if usuario is None:
        if json_pedido:
            raise HTTPException(401)
        return RedirectResponse("/entrar", 303)
    usuario.notificaciones = form.get("encendidas") == "1"
    db.commit()
    if json_pedido:
        return JSONResponse({"ok": True, "estado": push.estado(usuario)})
    return RedirectResponse("/notificaciones?ok=cuenta", 303)


@router.post("/notificaciones/suscribir")
def suscribir(request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db)):
    """Guarda la suscripción de este navegador, ligada a la sesión en curso. Tras un toque, además enciende la cuenta.
    Con `auto=1` (al abrir la app, sin tocar nada) no cambia el interruptor: encendido, repara o toma la suscripción; si no,
    solo quita de este navegador la de otra cuenta. `activa` dice si quedó recibiendo."""
    if usuario is None:
        raise HTTPException(401)
    endpoint, automatica = str(form.get("endpoint", "")), form.get("auto") == "1"
    if automatica and usuario.notificaciones is not True:
        push.liberar(db, usuario.id, endpoint)
        return JSONResponse({"ok": True, "activa": False})
    if not automatica:
        usuario.notificaciones = True   # lo guarda el commit de `suscribir`; si la suscripción no vale, no se guarda nada
    try:
        push.suscribir(db, usuario.id, auth.hash_token(request.cookies.get(auth.COOKIE_SESION, "")),
                       endpoint, str(form.get("p256dh", "")), str(form.get("auth", "")))
    except ValueError:
        raise HTTPException(422, "Suscripción inválida") from None
    return JSONResponse({"ok": True, "activa": True})


@router.post("/notificaciones/prueba")
def prueba(request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db), cfg=Depends(settings)):
    """Una de prueba, solo a los dispositivos de esta persona; una cada 30 s. Con las notificaciones apagadas no sale."""
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    if usuario.notificaciones is not True:
        return RedirectResponse("/notificaciones?error=apagadas", 303)
    ultimo = request.app.state.push_prueba
    ahora = time.monotonic()
    if ahora - ultimo.get(usuario.id, -ESPERA_PRUEBA_S) < ESPERA_PRUEBA_S:
        return RedirectResponse("/notificaciones?error=espera", 303)
    ultimo[usuario.id] = ahora
    n = push.notificar(db, cfg, usuario, "prueba", lambda idioma: (i18n.t("notif.prueba_t", idioma), i18n.t("notif.prueba_x", idioma)), "/notificaciones", "prueba",
                       mandar=request.app.state.mandar_push)
    return RedirectResponse("/notificaciones?" + ("ok=prueba" if n else "error=prueba"), 303)
