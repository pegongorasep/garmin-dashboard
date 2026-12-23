"""In-app update prompt: the public endpoint and scripts/version_app.py."""
import json
import sys
from pathlib import Path

import pytest

from web import app_version

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import version_app  # noqa: E402


@pytest.fixture
def fijar(monkeypatch):
    def _f(datos):
        monkeypatch.setattr(app_version, "cargar", lambda: datos)
    return _f


@pytest.mark.parametrize("modo,build,esperado", [
    ("nada", 3, "nada"), ("opcional", 3, "opcional"), ("obligatorio", 3, "obligatorio"),
    ("opcional", 5, "nada"), ("obligatorio", 5, "nada"), ("obligatorio", 9, "nada"), ("raro", 1, "nada"),
])
def test_accion(web_ctx, fijar, modo, build, esperado):
    fijar({"ios": {"build": 5, "modo": modo}, "android": {"build": 5, "modo": "nada"}})
    r = web_ctx.cliente().get(f"/api/app/version?plataforma=ios&build={build}")
    assert r.status_code == 200 and r.json()["accion"] == esperado and r.json()["build"] == 5
    assert "max-age=60" in r.headers["cache-control"]


def test_url_y_plataformas(web_ctx, fijar):
    fijar({"ios": {"build": 5, "modo": "obligatorio"}, "android": {"build": 7, "modo": "opcional"}})
    cl = web_ctx.cliente()
    a = cl.get("/api/app/version?plataforma=android&build=1").json()
    assert a["accion"] == "opcional" and "play.google.com" in a["url"]
    assert cl.get("/api/app/version?plataforma=ios&build=1").json()["url"].endswith("/id6849675279")


@pytest.mark.parametrize("q", ["", "plataforma=ios", "build=1", "plataforma=windows&build=1", "plataforma=ios&build=x", "plataforma=ios&build=-1"])
def test_parametros_malos(web_ctx, q):
    assert web_ctx.cliente().get(f"/api/app/version?{q}").status_code == 400


def test_archivo_real_es_valido():
    app_version.cargar.cache_clear()
    d = app_version.cargar()
    assert set(d) == {"ios", "android"} and all(v["modo"] in app_version.MODOS for v in d.values())


def test_script(tmp_path):
    f = tmp_path / "v.json"
    f.write_text(json.dumps({"ios": {"build": 5, "modo": "nada"}}))
    version_app.actualizar("ios", 6, "obligatorio", f)
    version_app.actualizar("android", 2, "opcional", f)
    assert json.loads(f.read_text()) == {"ios": {"build": 6, "modo": "obligatorio"}, "android": {"build": 2, "modo": "opcional"}}
    with pytest.raises(ValueError):
        version_app.actualizar("ios", 5, "nada", f)       # never lowers
    with pytest.raises(ValueError):
        version_app.actualizar("ios", 7, "mucho", f)
    with pytest.raises(ValueError):
        version_app.actualizar("web", 7, "nada", f)


def test_store_links_only_what_is_public(tmp_path, monkeypatch):
    archivo = tmp_path / "v.json"
    monkeypatch.setattr(app_version, "ARCHIVO", archivo)
    assert app_version.store_links() == []
    archivo.write_text('{"tiendas": {"android": "https://play.google.com/x", "ios": ""}}', encoding="utf-8")
    assert app_version.store_links() == [{"id": "android", "url": "https://play.google.com/x"}]


def test_version_answer_carries_the_rescan_order(web_ctx):
    """The apps ask this on every launch, so they learn about a re-read without having anything to upload."""
    from web.sources import routes
    r = web_ctx.cliente().get("/api/app/version?plataforma=ios&build=1").json()
    assert r["releer"] == {"id": routes.RESCAN_ID, "dias": routes.RESCAN_DAYS}
