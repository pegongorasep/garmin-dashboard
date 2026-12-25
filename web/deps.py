"""Dependencias compartidas de las rutas (`APIRouter`): leen de `request.app.state`, que arma `crear_app()`.

Cada app tiene su propio `app.state` (settings, sesiones, plantillas), así que varias apps en un proceso no se mezclan.
Todos los módulos con rutas usan estas funciones con `router = APIRouter()`.
"""
import secrets
from datetime import date

import anyio
from fastapi import Depends, HTTPException, Request
from fastapi.responses import Response

from . import auth, reglas_uso


class ReglasPendientes(Exception):
    """The person has not accepted the current terms of use; `crear_app` turns it into a redirect (pages) or a 403 (APIs)."""


def settings(request: Request):
    return request.app.state.settings


def get_db(request: Request):
    from . import avisos   # aquí adentro: avisos -> grupos -> calculo -> tubo -> deps
    db = request.app.state.sesiones()
    try:
        yield db
    finally:
        avisos.enviar_pendientes(db, request.app.state.settings, request.app.state.mandar_push)   # avisos de cambios del coach: nunca lanza
        db.close()


def actual(request: Request, db=Depends(get_db)):
    """El usuario de la sesión, o None. Si es una cuenta de prueba lo anota: las páginas muestran la franja."""
    u = auth.usuario_de_sesion(db, request.cookies.get(auth.COOKIE_SESION))
    request.state.sin_sesion = u is None   # `render` lo usa: una página sin sesión borra la copia de data.json
    request.state.unidad = u.unidades if u is not None else None   # km | mi: the texts of Python (Tu viaje...) come out in it
    if u is not None and auth.es_correo_prueba(u.correo):
        request.state.cuenta_prueba = u.correo
    if u is not None and u.letra in ("grande", "muy_grande"):
        request.state.letra = u.letra   # `render` y `/` lo ponen en <html data-letra>
    if reglas_uso.pendiente(request.app.state.settings, u) and not reglas_uso.exenta(request.url.path):
        raise ReglasPendientes()
    return u


def pagina_suspendida(request: Request) -> Response:
    """Sign-in of an account the admin suspended: a clear page (no session is created), not a bounce back to /entrar."""
    return render(request, "mensaje.html", status=403, titulo=request.state.t("mod.suspendida_t"), texto=request.state.t("mod.suspendida_x"), sin_volver=True)


def fecha_texto(request: Request, iso) -> str:
    """«20 nov 2026» / «Nov 20, 2026» for the language of the page (the same text as a stamp date of Tu viaje); anything that is not an
    ISO date comes back as it is. Pages use it as `fdate(...)` so a date is never shown raw as 2027-01-03."""
    try:
        d = date.fromisoformat(str(iso))
    except ValueError:
        return str(iso)
    from dashboard import i18n   # inside: deps stays light for the modules that import it first
    meses = i18n.t("motor.meses_cortos", request.state.idioma).split(",")
    return request.state.t("viaje.fecha", d=d.day, m=meses[d.month - 1], a=d.year)


def render(request: Request, nombre: str, status: int = 200, **ctx) -> Response:
    cfg = request.app.state.settings
    cookie = request.cookies.get(auth.COOKIE_CSRF)
    nueva = cookie is None
    cookie = cookie or secrets.token_urlsafe(24)
    # sin cookie de sesión, o con una que `actual` ya vio que no vale
    sin_sesion = not request.cookies.get(auth.COOKIE_SESION) or getattr(request.state, "sin_sesion", False)
    invita = None
    if "invita" not in ctx and request.cookies.get("oauth_volver", "").startswith("/grupos/unirse/"):
        from . import invita_contexto   # inside: only the sign-up pages of an invitation ever need it
        with request.app.state.sesiones() as db:
            invita = invita_contexto.de_cookie(db, request.cookies.get("oauth_volver", ""))
    resp = request.app.state.plantillas.TemplateResponse(
        request, nombre, {"invita": invita, "csrf": auth.campo_csrf(cfg.secret_key, cookie), "t": request.state.t, "tn": request.state.tn,
                          "idioma": request.state.idioma, "settings": cfg, "fdate": lambda iso: fecha_texto(request, iso),
                          "cuenta_prueba": getattr(request.state, "cuenta_prueba", None),
                          "letra": getattr(request.state, "letra", None),
                          "sin_sesion": sin_sesion, **ctx}, status_code=status)
    if nueva:
        resp.set_cookie(auth.COOKIE_CSRF, cookie, httponly=True, secure=cfg.cookie_segura, samesite="lax", path="/")
    return resp


# Las rutas son `def` (corren en un hilo). Lo único que necesita el event loop, leer el cuerpo de la petición, va en estas
# dependencias `async` (o en `cuerpo`): no tocan la base ni hacen trabajo pesado.

async def campos(request: Request):
    """Campos del formulario POST sin verificar nada (solo para APIs sin cookies, como `/oauth/token`)."""
    return await request.form()


def cuerpo(request: Request) -> bytes:
    """El cuerpo crudo de la petición, desde una ruta `def`. Se llama cuando la ruta ya decidió aceptarlo."""
    return anyio.from_thread.run(request.body)


async def formulario(request: Request):
    """Campos del formulario POST, con el token CSRF ya verificado (403 si falla). Se usa como `form=Depends(formulario)`,
    antes de `usuario`/`db` (así no se retiene una conexión mientras llega el cuerpo)."""
    form = await campos(request)
    if not auth.csrf_valido(request.app.state.settings.secret_key, request.cookies.get(auth.COOKIE_CSRF), form.get("csrf")):
        raise HTTPException(403, "Token CSRF inválido")
    return form


def idioma_de_pagina(request: Request) -> str | None:
    """The language the person chose or the browser asked for (cookie, Accept-Language); None when nothing said so (the Spanish default
    is not a choice). Sign-in saves it on an account that has none."""
    return getattr(request.state, "idioma_elegido", None)


def poner_sesion(resp: Response, valor: str, cfg) -> None:
    """Cookie de sesión (misma que `crear_app` pone al entrar por correo)."""
    resp.set_cookie(auth.COOKIE_SESION, valor, max_age=auth.DIAS_SESION * 86400, httponly=True,
                    secure=cfg.cookie_segura, samesite="lax", path="/")


def doble(router, metodo: str, ruta: str, fn) -> None:
    """Registra la misma ruta para uno mismo y para el atleta de un coach (`/a/{atleta_id}` + ruta)."""
    for base in ("", "/a/{atleta_id}"):
        getattr(router, metodo)(base + ruta)(fn)
