import sys
import types
from pathlib import Path

import pytest

# garmin-fit-sdk installs a stray top-level `tests` package; a regular package always beats this namespace one,
# so `from tests.x import ...` would land there. Pin `tests` to this folder before any test module imports it.
_aqui = types.ModuleType("tests")
_aqui.__path__ = [str(Path(__file__).resolve().parent)]
sys.modules["tests"] = _aqui

from ayudas import Falsa, ConSecretos, jwks_falso
from dashboard import i18n
from datos import CARPETAS

i18n.ESTRICTO = True   # en pruebas, una clave que falta lanza error

ROOT = Path(__file__).parent.parent


def pytest_addoption(parser):
    parser.addoption("--parte", metavar="i/n", help="correr solo la parte i de n (así reparte pruebas.yml las pruebas entre máquinas)")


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
                          admin_correo="pedro@example.com", exigir_reglas=False)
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



@pytest.fixture(params=CARPETAS)
def carpeta(request):
    """Carpeta de una persona (config.yaml, plan/, data/): los datos falsos y, si existen, los de Pedro."""
    return request.param


@pytest.fixture(autouse=True)
def _phone_only_light_everywhere(monkeypatch):
    """Test dates are older than the day the light became phone-only: apply the current rule to every date.
    tests/test_recovery_light.py checks the cut-off itself."""
    from datetime import date as _date

    from dashboard.metricas import recuperacion
    monkeypatch.setattr(recuperacion, "PHONE_ONLY_SINCE", _date.min)


@pytest.fixture(autouse=True)
def _no_join_notice_unless_asked(request, monkeypatch):
    """Joining a group sends a group push. Most tests count pushes and join people only to set the scene, so they run without it;
    the tests that mark `con_aviso_entrada` get the real push. (The chat line is separate: `chat.linea_de_membresia`, see `ayudas.tres`.)"""
    if request.node.get_closest_marker("con_aviso_entrada"):
        return
    from web import grupos
    monkeypatch.setattr(grupos, "_avisar_entrada", lambda *a, **k: None)


@pytest.fixture(autouse=True)
def _every_level_open_unless_testing_levels(request, monkeypatch):
    """Most tests pick routes of any level to set a scene up (a 310 km trip, a long group route). They run with every level open; only
    tests/test_viaje_niveles.py (the unlocking rule itself) sees the real history."""
    if request.module.__name__ == "test_viaje_niveles":
        return
    from web import viaje_niveles
    todos = set(range(1, 8))
    monkeypatch.setattr(viaje_niveles, "terminados_personal", lambda db, uid: todos)
    monkeypatch.setattr(viaje_niveles, "terminados_grupo", lambda db, grupo_id: todos)
