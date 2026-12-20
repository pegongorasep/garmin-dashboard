"""Public landing at "/": signed-out visitors see it, signed-in people keep their app, the native apps are sent to sign-in."""
import json
import re

from dashboard import i18n
from web import ROOT
from ayudas import listo

ESTATICOS = ROOT / "web" / "estaticos"


def test_signed_out_sees_the_landing(web_ctx):
    r = web_ctx.cliente().get("/")
    assert r.status_code == 200
    html = r.text
    assert '<html lang="es"' in html and "ld-hero" in html and "/estaticos/landing.js" in html and "/estaticos/landing.css" in html
    assert 'name="robots"' not in html and "noindex" not in html
    assert '<meta name="description"' in html and "<title>Ahí la Llevas · " in html
    assert html.count('href="/entrar"') >= 4 and "disabled" in html and "MUY PRONTO" in html
    assert '<main id="app"' not in html and "<script>" not in html and not re.search(r"<script(?![^>]*\bsrc=)", html)   # CSP: no inline scripts
    assert "InBody" not in html and "inbody" not in html.lower()


def test_landing_in_english(web_ctx):
    html = web_ctx.cliente().get("/", headers={"accept-language": "en"}).text
    assert '<html lang="en"' in html and "Create account" in html and "COMING SOON" in html and "Crear cuenta" not in html


def test_signed_in_goes_to_the_app_not_the_landing(web_ctx):
    _, cl = listo(web_ctx)
    html = cl.get("/").text
    assert '<main id="app"' in html and "ld-hero" not in html


def test_native_app_is_sent_to_sign_in(web_ctx):
    r = web_ctx.cliente().get("/", headers={"user-agent": "AhiLaLlevasApp/1.0 Android"})
    assert r.status_code == 303 and r.headers["location"] == "/entrar"
    cl = web_ctx.cliente()
    cl.cookies.set("ahi_app", "ios/5")
    r = cl.get("/")
    assert r.status_code == 303 and r.headers["location"] == "/entrar"


def test_landing_assets_are_served(web_ctx):
    cl = web_ctx.cliente()
    for ruta in ("/estaticos/landing.js", "/estaticos/landing.css", "/estaticos/landing_demo_es.json", "/estaticos/landing_demo_en.json", "/tema.js", "/viaje_mapa.js", "/bailes.js"):
        assert cl.get(ruta).status_code == 200, ruta


def test_every_js_text_exists_in_both_languages():
    js = (ESTATICOS / "landing.js").read_text()
    claves = set(re.findall(r'"(sitio\.landing\.[a-z_0-9]+)"', js)) | {f"sitio.landing.pieza_{p}" for p in ("jipi", "guayabera", "huaraches", "jade")}
    assert len(claves) > 20
    for idioma in ("es", "en"):
        faltan = claves - set(i18n.cargar(idioma))
        assert not faltan, sorted(faltan)


def test_demo_data_is_neutral_and_complete():
    for idioma in ("es", "en"):
        texto = (ESTATICOS / f"landing_demo_{idioma}.json").read_text()
        d = json.loads(texto)
        assert set(d) == {"yucatan", "holanda"}
        for pais, ruta in (("yucatan", "chichen"), ("holanda", "amsterdam")):
            assert d[pais]["estado"] == "en_camino" and d[pais]["ruta"]["id"] == ruta and any(r["id"] == ruta for r in d[pais]["rutas"])
        assert not re.search(r"\d{4}-\d{2}-\d{2}|@|activityName|usuario|correo", texto), "personal-looking data in the demo"
        assert set(d["yucatan"]) == {"estado", "pais", "mapa", "ruta", "km", "pct", "faltan", "textos", "rutas"}
