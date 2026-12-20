"""R3: la web corre en un solo proceso con un solo event loop. Ningún trabajo con red, base o cálculo corre en él."""
import asyncio
import importlib
import inspect
import pkgutil
import threading

import httpx
from fastapi.routing import APIRoute

import web
from ayudas import csrf_de
from web import auth, deps
from web.db import crear_motor

BASE = "https://ahilallevas.test"
SIN_CSRF = {"/api/tubo/instrucciones", "/api/tubo/avance", "/api/tubo/subida", "/api/tubo/registro", "/api/error", "/api/uso", "/api/app/codigo", "/api/app/entrar", "/api/app/google", "/api/app/apple", "/api/app/liga", "/api/app/salida", "/api/app/dispositivo", "/oauth/registro", "/oauth/token", "/entrar/apple/vuelta"}   # sin cookies (la última: el POST de Apple, validado por estado + nonce + firma)


def _rutas():
    for m in pkgutil.iter_modules(web.__path__):
        if m.ispkg:
            continue
        router = getattr(importlib.import_module(f"web.{m.name}"), "router", None)
        yield from (r for r in getattr(router, "routes", []) if isinstance(r, APIRoute))


def _dependencias(dependant):
    for d in dependant.dependencies:
        yield d.call
        yield from _dependencias(d)


def test_ninguna_ruta_corre_en_el_event_loop():
    """Una ruta `async def` frena a todas las demás mientras espera un correo, a GitHub, a la base o calcula."""
    rutas = list(_rutas())
    assert len(rutas) > 100   # la búsqueda sí encuentra las rutas
    assert [r.path for r in rutas if inspect.iscoroutinefunction(r.endpoint)] == []
    # las únicas dependencias `async` son las que leen el cuerpo de la petición
    asincronas = {c for r in rutas for c in _dependencias(r.dependant)
                  if inspect.iscoroutinefunction(c) or inspect.isasyncgenfunction(c)}
    assert asincronas <= {deps.formulario, deps.campos}


def test_todo_post_verifica_el_csrf():
    sin = {r.path for r in _rutas() if "POST" in r.methods and deps.formulario not in set(_dependencias(r.dependant))}
    assert sin == SIN_CSRF


class CorreoDetenido:
    """Un correo que no sale hasta que la prueba lo suelta (sin depender de tiempos)."""

    def __init__(self):
        self.soltar, self.llegados = threading.Event(), []

    def __call__(self, settings, para, asunto, texto):
        self.llegados.append(para)
        self.soltar.wait(10)


async def _hasta(condicion):
    for _ in range(500):
        if condicion():
            return
        await asyncio.sleep(0.01)
    raise AssertionError("no pasó a tiempo")


async def _entrar(cl, correo):
    campo = csrf_de((await cl.get("/entrar")).text)
    return asyncio.create_task(cl.post("/entrar", data={"csrf": campo, "correo": correo}))


def _preparar(ctx):
    with ctx.sesiones() as db:
        for c in ("a@example.com", "b@example.com"):
            auth.crear_admin(db, c)
    correo = ctx.app.state.enviar = CorreoDetenido()
    return correo, lambda: httpx.AsyncClient(transport=httpx.ASGITransport(app=ctx.app), base_url=BASE)


def test_con_un_correo_lento_salud_responde_de_inmediato(web_ctx):
    correo, cliente = _preparar(web_ctx)

    async def prueba():
        async with cliente() as cl, cliente() as otro:
            entrando = await _entrar(cl, "a@example.com")
            await _hasta(lambda: correo.llegados)
            r = await asyncio.wait_for(otro.get("/salud"), 5)
            assert r.status_code == 200 and not entrando.done()   # contestó con el correo todavía en camino
            correo.soltar.set()
            assert (await entrando).status_code == 200
    try:
        asyncio.run(prueba())
    finally:
        correo.soltar.set()


def test_un_doble_envio_espera_su_turno_y_los_demas_no(web_ctx):
    correo, cliente = _preparar(web_ctx)

    async def prueba():
        async with cliente() as cl, cliente() as otro:
            uno = await _entrar(cl, "a@example.com")
            await _hasta(lambda: len(correo.llegados) == 1)
            repetido = await _entrar(cl, "a@example.com")   # el mismo navegador
            ajeno = await _entrar(otro, "b@example.com")
            await _hasta(lambda: "b@example.com" in correo.llegados)
            assert correo.llegados == ["a@example.com", "b@example.com"]   # el repetido sigue esperando
            correo.soltar.set()
            assert [(await t).status_code for t in (uno, repetido, ajeno)] == [200, 200, 200]
            assert correo.llegados.count("a@example.com") == 2
    try:
        asyncio.run(prueba())
    finally:
        correo.soltar.set()


def test_el_pool_de_postgres_alcanza_para_los_hilos():
    pool = crear_motor("postgresql+psycopg://u:p@localhost/x").pool   # no conecta
    assert pool.size() == 5 and pool._max_overflow == 40


def test_una_invitacion_no_se_gasta_dos_veces_aunque_se_haya_leido_antes(web_ctx):
    """Dos envíos a la vez: el segundo ya la había visto vigente; aun así no crea otra cuenta."""
    with web_ctx.sesiones() as db:
        token = auth.crear_invitacion(db, None)
    with web_ctx.sesiones() as tarde, web_ctx.sesiones() as pronto:
        assert auth.invitacion_vigente(tarde, token) is not None
        tarde.commit()
        assert auth.aceptar_invitacion(pronto, token, "a@example.com") is not None
        assert auth.aceptar_invitacion(tarde, token, "b@example.com") is None
        assert auth.buscar_por_correo(tarde, "b@example.com") is None
