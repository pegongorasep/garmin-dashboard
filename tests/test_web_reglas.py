"""M3 (docs/PLAN_TIENDAS.md): terms of use page, sign-up checkbox, one-time acceptance for existing people."""
import io
import json
import zipfile

import pytest

from ayudas import codigo_de, csrf_de, listo
from web import reglas_uso
from web.modelos import Usuario


@pytest.fixture
def estricta(web_ctx):
    """Context whose `listo()` signs in with the gate off; `uno` turns it on afterwards (the shared fixture has it off)."""
    return web_ctx


def uno(ctx, **kw):
    uid, cl = listo(ctx, **kw)
    ctx.settings.exigir_reglas = True
    return uid, cl


def _usuario(ctx, uid):
    with ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        return u.reglas_aceptadas, u.reglas_version


def test_pagina_publica_es_y_en(web_ctx):
    anon = web_ctx.cliente()
    es = anon.get("/reglas")
    assert es.status_code == 200 and "Cero tolerancia" in es.text
    assert "13 años" in es.text and "24 horas" in es.text and 'href="/privacidad"' in es.text
    en = anon.get("/reglas", headers={"Accept-Language": "en"})
    assert "Zero tolerance" in en.text and "24 hours" in en.text and "13 or older" in en.text


def test_enlaces_en_privacidad_y_pie(web_ctx):
    anon = web_ctx.cliente()
    assert 'href="/reglas"' in anon.get("/privacidad").text
    _, cl = listo(web_ctx)
    assert 'href="/reglas"' in cl.get("/").text
    assert 'href="/reglas"' in cl.get("/privacidad/mis-datos").text


def test_el_registro_exige_la_casilla(estricta):
    estricta.settings.exigir_reglas = True
    anon = estricta.cliente()
    html = anon.get("/entrar").text
    assert 'name="reglas"' in html and "required" in html
    r = anon.post("/entrar", data={"csrf": csrf_de(html), "correo": "nueva@x.com"})
    assert r.status_code == 400 and not estricta.enviados
    r = anon.post("/entrar", data={"csrf": csrf_de(html), "correo": "nueva@x.com", "reglas": "on"})
    assert r.status_code == 200 and estricta.enviados
    r = anon.post("/entrar/codigo", data={"csrf": csrf_de(html), "correo": "nueva@x.com", "codigo": codigo_de(estricta)})
    assert r.status_code == 303   # to «¿Es tu primera vez?»; the box ticked travels with the parked registration
    r = anon.post(r.headers["location"] + "/crear", data={"csrf": csrf_de(anon.get(r.headers["location"]).text)})
    assert r.status_code == 303
    with estricta.sesiones() as db:
        u = db.query(Usuario).filter_by(correo="nueva@x.com").one()
        assert u.reglas_aceptadas is not None and u.reglas_version == reglas_uso.VERSION


def test_existente_no_queda_aceptado_por_otro(estricta):
    uid, _ = uno(estricta)   # already signed in once (verified)
    anon = estricta.cliente()
    html = anon.get("/entrar").text
    anon.post("/entrar", data={"csrf": csrf_de(html), "correo": "a@x.com", "reglas": "on"})
    assert _usuario(estricta, uid) == (None, None)


def test_interstitial_para_quien_ya_tiene_cuenta(estricta):
    uid, cl = uno(estricta)
    r = cl.get("/")
    assert r.status_code == 303 and r.headers["location"].startswith("/reglas/aceptar")
    assert cl.get("/ajustes").status_code == 303
    r = cl.get("/data.json")
    assert r.status_code == 403 and r.json() == {"error": "reglas"}
    page = cl.get("/reglas/aceptar")
    assert page.status_code == 200 and 'name="acepto"' in page.text
    # without the box nothing is saved
    r = cl.post("/reglas/aceptar", data={"csrf": csrf_de(page.text), "siguiente": "/"})
    assert r.status_code == 303 and "error=1" in r.headers["location"] and _usuario(estricta, uid) == (None, None)
    r = cl.post("/reglas/aceptar", data={"csrf": csrf_de(page.text), "siguiente": "/ajustes", "acepto": "on"})
    assert r.status_code == 303 and r.headers["location"] == "/ajustes"
    aceptada, version = _usuario(estricta, uid)
    assert aceptada is not None and version == reglas_uso.VERSION
    assert cl.get("/ajustes").status_code == 200


def test_rutas_exentas(estricta):
    _, cl = uno(estricta)
    for ruta in ("/reglas", "/privacidad", "/salir", "/privacidad/mis-datos", "/salud", "/reglas/aceptar"):
        assert cl.get(ruta).status_code == 200, ruta
    assert reglas_uso.exenta("/api/app/actividades") and reglas_uso.exenta("/api/tubo/subir") and reglas_uso.exenta("/mcp")
    assert not reglas_uso.exenta("/api/uso") and not reglas_uso.exenta("/")


def test_version_nueva_vuelve_a_preguntar(estricta, monkeypatch):
    uid, cl = uno(estricta)
    page = cl.get("/reglas/aceptar")
    cl.post("/reglas/aceptar", data={"csrf": csrf_de(page.text), "siguiente": "/", "acepto": "on"})
    assert cl.get("/ajustes").status_code == 200
    monkeypatch.setattr(reglas_uso, "VERSION", reglas_uso.VERSION + 1)
    assert cl.get("/ajustes").status_code == 303


def test_la_descarga_incluye_la_fecha(estricta):
    uid, cl = uno(estricta)
    page = cl.get("/reglas/aceptar")
    cl.post("/reglas/aceptar", data={"csrf": csrf_de(page.text), "siguiente": "/", "acepto": "on"})
    z = zipfile.ZipFile(io.BytesIO(cl.get("/privacidad/mis-datos/descargar").content))
    cuenta = json.loads(z.read("cuenta.json"))
    assert cuenta["reglas_aceptadas"] and cuenta["reglas_version"] == reglas_uso.VERSION
