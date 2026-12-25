"""Arranque de la web: `crear_app()` solo configura (settings, `app.state`, middlewares, errores y el orden de los routers).
Las rutas viven en cada módulo (`router = APIRouter()`, dependencias en `deps.py`); las pruebas le pasan su propia base y su propio correo."""
import asyncio
import re
from datetime import datetime, timezone

import jwt
from urllib.parse import quote

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.concurrency import run_in_threadpool
from starlette.middleware.gzip import GZipMiddleware
from starlette.responses import Response

from dashboard import i18n

from .sources import routes as sources_routes
from .moderation import blocks as moderation_blocks, queue as moderation_queue, reports as moderation_reports
from . import (admin_panel, app_version, borrar_cuenta, formas_entrar, fotos_chat, actividad_web, caminata, admin, aprende, ajustes_web, ajustes_hub, app_monito, app_nativa, cuerpo_vistas, errores_js, fc_perfil, uso, zonas_web, auth, chat, coach, conexion, correo, cuenta, cuentas_prueba, demo_mundo, enlaces, entrada, feed,
               garmin_key, google, apple_web, registro_nuevo, grupos, mcp_servidor, letra, monito, notificaciones, oauth, onboarding, perfil, persona, usuario_web, buscar_personas, invitar_persona, plan_nuevo, plan_web, push, sitio, sync_web, tubo, unidades_web, version, viaje, viaje_grupo, zona, deps, reglas, mis_actividades, tube_farewell)
from .config import WEB, Settings, desde_entorno
from .db import crear_motor, crear_sesiones

CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
       "img-src 'self' data: blob:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")


def _idioma_de_cuenta(app, cookie: str) -> str | None:
    """Idioma guardado en la cuenta de esta sesión (síncrona: va en un hilo). Lo recuerda `app.state.memoria_idioma` (5 min), solo
    para el idioma: la sesión se valida y renueva en `actual`. Una sesión que no vale no se guarda. Siempre cierra su sesión de base."""
    memoria = app.state.memoria_idioma
    esta, idioma = memoria.leer(cookie)
    if esta:
        return idioma
    version = memoria.version()
    db = app.state.sesiones()
    try:
        u = auth.usuario_de_sesion(db, cookie)
        if u is None:
            return None
        idioma = u.idioma if u.idioma in i18n.idiomas() else None
        memoria.guardar(cookie, u.id, idioma, version)
        return idioma
    finally:
        db.close()


async def _idioma_de_la_peticion(request: Request, call_next):
    """Idioma: cuenta (si hay sesión) > cookie `idioma` > Accept-Language > es. Los estáticos nunca tocan la base;
    en las demás rutas la consulta corre en un hilo y su sesión ya está cerrada antes de seguir la petición."""
    disp = i18n.idiomas()
    elegido = None
    cookie = request.cookies.get(auth.COOKIE_SESION)
    if cookie and not sitio.es_estatico(request.url.path):
        elegido = await run_in_threadpool(_idioma_de_cuenta, request.app, cookie)
    if elegido is None and request.cookies.get("idioma") in disp:
        elegido = request.cookies["idioma"]
    senal = elegido or i18n.elegir(request.headers.get("accept-language"))   # a real choice: the account, the cookie or the browser's language
    elegido = senal or i18n.DEFECTO
    request.state.idioma = elegido
    request.state.idioma_elegido = senal
    unidad = lambda: getattr(request.state, "unidad", None) or "km"   # noqa: E731 - set by `actual` when the page knows the person
    request.state.t = lambda clave, **vars: i18n.t(clave, elegido, **({"u": unidad()} | vars))   # the numbers a page prints are already in the unit
    request.state.tn = lambda base, n, **vars: i18n.t(f"{base}_{'1' if n == 1 else 'n'}", elegido, n=n, **({"u": unidad()} | vars))   # plural: base_1 / base_n
    return await call_next(request)


def _de_quien(peticion: Request) -> str | None:
    """La llave del turno: quién manda (repo del tubo, sesión o cookie CSRF). None: sin identidad, no hace fila."""
    permiso = peticion.headers.get("authorization", "")
    if peticion.url.path.startswith("/api/tubo/"):
        try:   # sin verificar: solo ordena; la ruta es la que verifica el token
            return f"repo:{jwt.decode(permiso[7:].strip(), options={'verify_signature': False}).get('repository_id')}"
        except jwt.PyJWTError:
            pass
    return peticion.cookies.get(auth.COOKIE_SESION) or peticion.cookies.get(auth.COOKIE_CSRF)


BODY_CAP_DEFAULT = 512 * 1024   # forms and small JSON
_MB = 1024 * 1024
# (pattern, cap): each route's own limit plus room for the multipart wrapping. The route still checks its exact limit.
BODY_CAPS = (
    (re.compile(r"^/api/grupos/\d+/chat$"), 11 * _MB),            # chat photo, 10 MB
    (re.compile(r"^/perfil$"), 6 * _MB),                           # profile photo, 5 MB
    (re.compile(r"^(/a/\d+)?/cuerpo/subir$"), 9 * _MB),            # InBody sheet, 8 MB
    (re.compile(r"^/api/app/(actividades|sueno)$"), 9 * _MB),      # native uploads, 8 MB
    (re.compile(r"^/api/app/salida$"), 3 * _MB),                   # one outing with its route, 2 MB
    (re.compile(r"^/api/tubo/"), 11 * _MB),                        # tube upload, 10 MB compressed
)


def body_cap(path: str) -> int:
    """The most bytes a request to this path may carry."""
    return next((cap for pattern, cap in BODY_CAPS if pattern.search(path)), BODY_CAP_DEFAULT)


class _BodyTooLarge(Exception):
    pass


class _BodyCap:
    """Refuses a body over the route's cap: by its declared length before reading anything, and by counting when it streams
    without one. There is a single small instance, so a few huge anonymous bodies held in memory would take it down."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] in ("GET", "HEAD", "OPTIONS"):
            return await self.app(scope, receive, send)
        cap = body_cap(scope["path"])
        declared = dict(scope["headers"]).get(b"content-length", b"")
        if declared.isdigit() and int(declared) > cap:
            return await self._refuse(send)
        received = 0
        started = False
        over = False

        async def counted_receive():
            nonlocal received, over
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > cap:
                    over = True
                    raise _BodyTooLarge()
            return message

        async def watched_send(message):
            nonlocal started
            started = started or message["type"] == "http.response.start"
            await send(message)

        try:
            await self.app(scope, counted_receive, watched_send)
        except Exception:   # ours may arrive wrapped in a group by the middlewares inside
            if not over:
                raise
            if not started:
                await self._refuse(send)

    @staticmethod
    async def _refuse(send):
        await send({"type": "http.response.start", "status": 413,
                    "headers": [(b"content-type", b"text/plain; charset=utf-8"), (b"cache-control", b"no-store"),
                                (b"connection", b"close")]})
        await send({"type": "http.response.body", "body": b"Request body too large"})


class _UnoALaVez:
    """Las escrituras de un mismo remitente van de una en una (un doble toque no corre dos veces a la vez: las rutas corren en
    hilos y casi todas leen, deciden y escriben). Espera en el event loop, sin ocupar hilos; los demás no se frenan.
    `/mcp` queda fuera."""

    def __init__(self, app):
        self.app = app
        self.turnos: dict[str, list] = {}   # llave -> [candado, peticiones que lo usan]; solo mientras haya alguna

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] in ("GET", "HEAD", "OPTIONS") or scope["path"].startswith("/mcp"):
            return await self.app(scope, receive, send)
        llave = _de_quien(Request(scope))
        if llave is None:
            return await self.app(scope, receive, send)
        turno = self.turnos.setdefault(llave, [asyncio.Lock(), 0])
        turno[1] += 1
        try:
            async with turno[0]:
                await self.app(scope, receive, send)
        finally:
            turno[1] -= 1
            if not turno[1]:
                del self.turnos[llave]


class _GzipPorRuta:
    """Comprime (gzip, desde 1000 bytes) solo las rutas de `sitio.es_comprimible`; lo demás pasa sin tocarse."""

    def __init__(self, app):
        self.app = app
        self.gzip = GZipMiddleware(app, minimum_size=1000)

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and sitio.es_comprimible(scope["path"]):
            await self.gzip(scope, receive, send)
        else:
            await self.app(scope, receive, send)


def _coincide(si_ninguna: str, etag: str) -> bool:
    """`If-None-Match` contra un ETag débil: comparación débil (sin `W/`), lista separada por comas y `*`."""
    sin_w = lambda e: e.strip().removeprefix("W/")
    return any(c.strip() == "*" or sin_w(c) == sin_w(etag) for c in si_ninguna.split(","))


async def _cabeceras(request: Request, call_next):
    ruta = request.url.path
    versionado = request.method in ("GET", "HEAD") and (ruta.startswith("/estaticos/") or ruta[1:] in sitio.ESTATICOS_SITE) \
        and version.es_version_buena(ruta, request.query_params.get("v"))
    if versionado:   # la versión es el hash de su contenido: el archivo no cambia nunca con esa URL
        etag = f'W/"{request.query_params["v"]}"'   # débil: el gzip cambia el cuerpo
        if _coincide(request.headers.get("if-none-match", ""), etag):
            resp = Response(status_code=304)
        else:
            resp = await call_next(request)
        if resp.status_code in (200, 304):
            resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
            resp.headers["ETag"] = etag
            resp.headers["Vary"] = "Accept-Encoding"
            for k in ("set-cookie", "content-disposition", "last-modified"):
                if k in resp.headers:
                    del resp.headers[k]
    else:
        resp = await call_next(request)
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Referrer-Policy", "same-origin")
    resp.headers.setdefault("Content-Security-Policy", CSP)
    # HSTS solo por https (Cloud Run termina TLS y avisa con x-forwarded-proto); en local/http no
    if request.url.scheme == "https" or request.headers.get("x-forwarded-proto", "").split(",")[0].strip() == "https":
        resp.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    resp.headers.setdefault("Cache-Control", "no-store")   # un 404/500 o un archivo sin versión buena nunca se guarda
    return resp


def _reglas_pendientes(request: Request, exc):
    """Terms not accepted yet: pages go to the interstitial, JSON/API callers get a 403 they can recognize."""
    ruta = request.url.path
    if ruta.startswith("/api/") or ruta.endswith(".json"):
        return JSONResponse({"error": "reglas"}, status_code=403)
    return RedirectResponse("/reglas/aceptar" + ("?siguiente=" + quote(ruta) if request.method == "GET" else ""), 303)


def crear_app(settings: Settings | None = None, motor=None, enviar=None, reloj=None, mandar_push=None) -> FastAPI:
    settings = settings or desde_entorno()
    motor = motor or crear_motor(settings.database_url)
    app = FastAPI(title="Ahí la Llevas", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.settings, app.state.motor, app.state.sesiones = settings, motor, crear_sesiones(motor)
    fotos_chat.configurar(settings)
    app.state.enviar = enviar or correo.enviar
    app.state.mandar_push = mandar_push or push.mandar_http   # las pruebas lo cambian: jamás tocan la red
    app.state.memoria_idioma = auth.MemoriaIdioma()   # idioma por sesión (solo eso; ver auth.MemoriaIdioma)
    app.state.push_prueba = {}   # usuario_id -> último «mándame una de prueba» (límite de una cada 30 s)
    app.state.reloj = reloj or (lambda: datetime.now(timezone.utc))   # las pruebas lo cambian para fijar «hoy»
    app.state.plantillas = Jinja2Templates(directory=str(WEB / "plantillas"))
    app.state.plantillas.env.filters["negritas"] = sitio.negritas
    app.state.plantillas.env.filters["est"] = version.con_version   # {{ "/base.js"|est }}: el archivo con su versión
    app.state.plantillas.env.globals["version_app"] = version.version_app   # {{ version_app() }}: «v186» en el pie
    app.mount("/estaticos", StaticFiles(directory=str(WEB / "estaticos")), name="estaticos")
    app.add_exception_handler(deps.ReglasPendientes, _reglas_pendientes)
    app.add_middleware(_UnoALaVez)   # el primero que se agrega queda pegado a las rutas
    app.middleware("http")(_idioma_de_la_peticion)
    app.middleware("http")(_cabeceras)
    app.add_middleware(_GzipPorRuta)
    app.add_middleware(_BodyCap)   # el último que se agrega queda por fuera de todos: nada lee un cuerpo antes

    # El orden importa: /plan/nuevo antes de /plan/{...}; el sitio (`/{archivo}`) siempre al final.
    for modulo in (entrada, tubo, onboarding, ajustes_web, ajustes_hub, cuerpo_vistas, fc_perfil, zonas_web, actividad_web, caminata, plan_nuevo, plan_web, coach, oauth, perfil, grupos, feed, chat,
                   persona, usuario_web, buscar_personas, invitar_persona, notificaciones, aprende, cuenta, formas_entrar, borrar_cuenta, admin, admin_panel, cuentas_prueba, demo_mundo, google, apple_web, registro_nuevo, app_nativa, app_version, app_monito, conexion, sync_web, garmin_key, errores_js, uso, viaje, viaje_grupo, monito, letra, unidades_web, zona, sources_routes, enlaces, moderation_reports, moderation_blocks, moderation_queue, reglas, mis_actividades, tube_farewell):
        app.include_router(modulo.router)
    mcp_servidor.montar_mcp(app, settings)
    app.include_router(sitio.router)
    return app


def __getattr__(nombre):
    """`uvicorn web.app:app`: la app se arma (con las variables de entorno) solo cuando alguien la pide."""
    if nombre == "app":
        globals()["app"] = crear_app()
        return globals()["app"]
    raise AttributeError(nombre)
