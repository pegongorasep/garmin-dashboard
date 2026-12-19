"""Distance unit of the account: set from the region, changed in Settings, part of the cache key and the download."""
import io
import json
import zipfile

from ayudas import csrf_de, listo
from test_web_perfil import enviar, usuario_sin_nombre
from web import calculo, unidades_web
from web.modelos import Usuario


def post(cl, url, **campos):
    return cl.post(url, data={"csrf": csrf_de(cl.get("/ajustes").text), **campos})


def unidad(ctx, uid):
    with ctx.sesiones() as db:
        return db.get(Usuario, uid).unidades


def primera_vez(ctx, idioma):
    uid, cl = usuario_sin_nombre(ctx)
    cl.headers["accept-language"] = idioma
    enviar(cl)
    return uid, cl


def test_region_decide_al_crear_la_cuenta(web_ctx):
    assert unidad(web_ctx, primera_vez(web_ctx, "en-US,en;q=0.9")[0]) == "mi"


def test_es_mx_es_km(web_ctx):
    assert unidad(web_ctx, primera_vez(web_ctx, "es-MX,es;q=0.9")[0]) == "km"


def test_en_a_secas_es_km(web_ctx):
    assert unidad(web_ctx, primera_vez(web_ctx, "en")[0]) == "km"


def test_cambiar_en_ajustes_y_data_json(web_ctx):
    uid, cl = listo(web_ctx)
    assert cl.get("/data.json").json()["ui"]["distancia"] == "km"
    r = post(cl, "/unidades", unidades="mi")
    assert r.headers["location"] == "/ajustes" and unidad(web_ctx, uid) == "mi"
    assert cl.get("/data.json").json()["ui"]["distancia"] == "mi"   # la caché no sirve la unidad vieja
    post(cl, "/unidades", unidades="furlongs")
    assert unidad(web_ctx, uid) == "mi"
    assert 'name="unidades"' not in cl.get("/ajustes").text   # row hidden until the site paints miles


def test_la_fila_aparece_si_se_enciende(web_ctx, monkeypatch):
    monkeypatch.setattr(unidades_web, "UNITS_SETTING_VISIBLE", True)
    uid, cl = listo(web_ctx)
    assert 'name="unidades"' in cl.get("/ajustes").text


def test_la_llave_de_cache_cambia_con_la_unidad(web_ctx):
    uid, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        a = calculo.huella(db, u, "2026-01-01")
        u.unidades = "mi"
        assert calculo.huella(db, u, "2026-01-01") != a


def test_unidades_exige_sesion_y_csrf(web_ctx):
    assert web_ctx.cliente().post("/unidades", data={"unidades": "mi"}).status_code == 403
    uid, cl = listo(web_ctx)
    assert cl.post("/unidades", data={"csrf": "malo", "unidades": "mi"}).status_code == 403
    assert unidad(web_ctx, uid) is None


def test_la_descarga_de_cuenta_trae_la_unidad(web_ctx):
    uid, cl = listo(web_ctx)
    post(cl, "/unidades", unidades="mi")
    z = zipfile.ZipFile(io.BytesIO(cl.get("/privacidad/mis-datos/descargar").content))
    assert json.loads(z.read("cuenta.json"))["unidades"] == "mi"
