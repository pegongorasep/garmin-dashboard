from pathlib import Path

import pytest


from ayudas import Falsa, ConSecretos, jwks_falso
from dashboard import i18n
from datos import CARPETAS

i18n.ESTRICTO = True   # en pruebas, una clave que falta lanza error

ROOT = Path(__file__).parent.parent


def pytest_addoption(parser):
    parser.addoption("--parte", metavar="i/n", help="correr solo la parte i de n (así reparte web.yml las pruebas entre máquinas)")


def pytest_collection_modifyitems(config, items):
    """`--parte 2/3` deja las pruebas 2, 5, 8…: una y una, cada parte recibe pruebas de todos los archivos y quedan parejas."""
    if parte := config.getoption("--parte"):
        i, _, n = parte.partition("/")
        if not (i.isdigit() and n.isdigit() and 1 <= int(i) <= int(n)):
            raise pytest.UsageError(f"--parte debe ser i/n con 1 <= i <= n, no «{parte}»")
        items[:] = items[int(i) - 1::int(n)]


@pytest.fixture
def web_ctx():
    """App de la web con SQLite en memoria, correo falso (lista `enviados`) y cliente HTTPS."""
    from fastapi.testclient import TestClient

    from web.app import crear_app
    from web.config import Settings
    from web.db import crear_motor, crear_sesiones
    from web.modelos import Base

    class Ctx:
        pass

    c = Ctx()
    c.settings = Settings(database_url="sqlite://", secret_key="prueba-secreta", base_url="https://ahilallevas.test",
                          admin_correo="pedro@example.com")
    c.motor = crear_motor(c.settings.database_url)
    Base.metadata.create_all(c.motor)
    c.sesiones = crear_sesiones(c.motor)
    c.enviados = []
    c.push_enviados = []   # los `Envio` que habría mandado el push (la red nunca se toca en pruebas)
    c.push_codigos = []    # códigos que devuelve el push falso, uno por envío (vacío = 201 para todos)

    def mandar_push(envios):
        c.push_enviados.extend(envios)
        return [c.push_codigos.pop(0) if c.push_codigos else 201 for _ in envios]
    c.app = crear_app(c.settings, c.motor, enviar=lambda s, para, asunto, texto: c.enviados.append((para, asunto, texto)), mandar_push=mandar_push)

    def cliente():
        return TestClient(c.app, base_url="https://ahilallevas.test", follow_redirects=False)
    c.cliente = cliente
    return c


@pytest.fixture
def ctx(web_ctx):
    """web_ctx con las llaves públicas de GitHub (JWKS) falsas, para el token OIDC del tubo."""
    web_ctx.app.state.jwks_fetch = lambda url: jwks_falso()
    web_ctx.app.state.__dict__.pop("jwks_cache", None)
    return web_ctx


@pytest.fixture
def gh(ctx):
    """App de GitHub falsa (`Falsa`) ya instalada en la web."""
    ctx.settings.github_app_id = ctx.settings.github_app_slug = ctx.settings.github_app_client_id = "x"
    ctx.settings.github_app_client_secret = ctx.settings.github_app_private_key = "x"
    f = Falsa()
    ctx.app.state.github_app = f
    return f


@pytest.fixture
def gh_con_secretos(gh, ctx):
    f = ConSecretos()
    ctx.app.state.github_app = f
    return f


@pytest.fixture
def regla_vieja(monkeypatch):
    """V7: `interruptor.viajes` ya es True para todos. Las pruebas de los caminos sin Viajes (los que V8 borra) piden la regla
    de la prueba (solo admins y cuentas `.test`) para seguir cubriéndolos hasta entonces."""
    from web import auth, interruptor
    monkeypatch.setattr(interruptor, "viajes", lambda u: bool(u.es_admin) or auth.es_correo_prueba(u.correo))


@pytest.fixture(params=CARPETAS)
def carpeta(request):
    """Carpeta de una persona (config.yaml, plan/, data/): los datos falsos y, si existen, los de Pedro."""
    return request.param
