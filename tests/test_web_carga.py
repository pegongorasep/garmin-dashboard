"""Carga V1: el idioma no bloquea el event loop ni abre la base en estáticos, y gzip solo donde va."""
import asyncio
import re
import threading

from web import app as app_mod, sitio
from ayudas import listo

GRANDE = "x" * 3000


def test_es_estatico_y_es_comprimible():
    for r in ("/app.js", "/sw.js", "/manifest.webmanifest", "/icono-192.png", "/estaticos/js.js", "/fuentes/Lexend-latin.woff2",
              "/i18n/es.json", "/a/5/i18n/es.json", "/salud"):
        assert sitio.es_estatico(r), r
    for r in ("/", "/ajustes", "/data.json", "/a/5/", "/api/sync", "/mcp"):
        assert not sitio.es_estatico(r), r
    for r in ("/app.js", "/sw.js", "/manifest.webmanifest", "/dibujo-github.svg", "/estaticos/paginas.css", "/i18n/es.json",
              "/a/5/i18n/es.json", "/data.json", "/a/5/data.json"):
        assert sitio.es_comprimible(r), r
    for r in ("/", "/ajustes", "/icono-192.png", "/fuentes/Lexend-latin.woff2", "/mcp", "/oauth/token", "/api/sync", "/a/5/", "/salud"):
        assert not sitio.es_comprimible(r), r


def test_gzip_en_estaticos_de_texto_y_no_en_imagenes_ni_paginas(web_ctx):
    _, cl = listo(web_ctx, "a@x.com")
    cab = {"Accept-Encoding": "gzip"}
    r = cl.get("/styles.css", headers=cab)
    assert r.status_code == 200 and r.headers["content-encoding"] == "gzip" and "Accept-Encoding" in r.headers["vary"]
    assert r.headers["content-type"].startswith("text/css")
    r = cl.get("/i18n/es.json", headers=cab)
    assert r.headers["content-encoding"] == "gzip" and r.json()
    r = cl.get("/data.json", headers=cab)
    assert r.status_code == 200 and r.headers["content-encoding"] == "gzip" and r.headers["cache-control"] == "no-store"
    assert r.headers["content-security-policy"] and r.headers["x-content-type-options"] == "nosniff"
    for ruta in ("/icono-512.png", "/fuentes/Lexend-latin.woff2", "/", "/ajustes", "/api/sync"):
        r = cl.get(ruta, headers=cab)
        assert "content-encoding" not in r.headers, ruta
    # sin Accept-Encoding: gzip no se comprime
    assert "content-encoding" not in cl.get("/styles.css", headers={"Accept-Encoding": "identity"}).headers


def test_data_json_error_y_head_siguen_bien(web_ctx):
    anonimo = web_ctx.cliente()
    cab = {"Accept-Encoding": "gzip"}
    r = anonimo.get("/data.json", headers=cab)
    assert r.status_code == 401 and r.json()["error"]
    _, cl = listo(web_ctx, "b@x.com")
    assert cl.get("/a/999999/data.json", headers=cab).status_code == 404
    h = cl.head("/styles.css", headers=cab)
    assert h.status_code in (200, 405) and h.content == b""
    assert cl.head("/data.json", headers=cab).status_code in (200, 405)


def test_idioma_de_la_cuenta_en_paginas_y_estatico_sin_base(web_ctx, monkeypatch):
    _, cl = listo(web_ctx, "c@x.com")
    llamadas = []
    real = app_mod._idioma_de_cuenta

    def espia(app, cookie):
        llamadas.append(threading.current_thread())
        return real(app, cookie)
    monkeypatch.setattr(app_mod, "_idioma_de_cuenta", espia)
    assert cl.get("/styles.css").status_code == 200
    assert cl.get("/i18n/es.json").status_code == 200
    assert llamadas == []   # estáticos con cookie de sesión: ni se consulta la base
    assert cl.get("/ajustes").status_code == 200
    assert len(llamadas) == 1


def test_consulta_de_idioma_no_corre_en_el_hilo_del_event_loop_y_cierra_su_sesion(web_ctx, monkeypatch):
    _, cl = listo(web_ctx, "d@x.com")
    real = app_mod._idioma_de_cuenta
    fabrica = web_ctx.app.state.sesiones
    hechos = []
    abiertas, cerradas = [], []

    def espia(app, cookie):
        try:
            asyncio.get_running_loop()
            en_el_loop = True
        except RuntimeError:   # en un hilo aparte no hay event loop corriendo
            en_el_loop = False
        antes = len(abiertas)
        r = real(app, cookie)
        hechos.append((en_el_loop, len(abiertas) - antes, len(cerradas)))
        return r

    def sesiones_espia():
        db = fabrica()
        abiertas.append(db)
        cierra = db.close

        def cerrar():
            cerradas.append(db)
            cierra()
        db.close = cerrar
        return db
    monkeypatch.setattr(app_mod, "_idioma_de_cuenta", espia)
    monkeypatch.setattr(web_ctx.app.state, "sesiones", sesiones_espia)
    assert cl.get("/ajustes").status_code == 200
    assert hechos and hechos[0][0] is False   # no corrió en el hilo del event loop
    assert hechos[0][1] == 1 and hechos[0][2] >= 1   # abrió una sesión y ya estaba cerrada al volver


def test_index_trae_la_pantalla_de_carga(web_ctx):
    _, cl = listo(web_ctx, "d@x.com")
    html = cl.get("/").text
    assert '<body class="cargando-app">' in html
    assert '<div id="carga" aria-live="polite"><div class="cargando pagina" role="status"><img src="/logo-carga-suelto.svg" width="96" height="96"' in html
    assert 'fill="var(--z' not in html and '<p class="frase"></p>' in html


def test_pronto_js_pedido_unico_de_data_json():
    """W2: solo index.html carga pronto.js (primer script del head); iniciar() lo consume una vez, con respaldo."""
    import re
    from pathlib import Path
    raiz = Path(__file__).resolve().parent.parent
    index = (raiz / "site/index.html").read_text()
    cabeza = index.split("</head>")[0]
    assert cabeza.index("<script") == cabeza.index('<script src="pronto.js">')
    assert cabeza.index('<script src="pronto.js">') < cabeza.index('rel="stylesheet"')
    for pagina in [*(raiz / "site").glob("*.html"), *(raiz / "web/plantillas").glob("*.html")]:
        if pagina.name != "index.html":
            assert "pronto.js" not in pagina.read_text(), pagina
    vistas = (raiz / "site/vistas.js").read_text()
    assert "window.PEDIDO_DATOS ||" in vistas and "window.PEDIDO_DATOS = null" in vistas
    pronto = (raiz / "site/pronto.js").read_text()
    assert 'fetch("data.json"' in pronto and "PEDIDO_DATOS.catch" in pronto
    # Pedidos de data.json: pronto.js, el respaldo de iniciar() y franja:lista (recargarDatos); ningún otro.
    for js in (raiz / "site").glob("*.js"):
        n = len(re.findall(r'fetch\("data\.json"', js.read_text()))
        assert n == {"pronto.js": 1, "vistas.js": 2}.get(js.name, 0), js.name
    assert "pronto.js" in sitio.ESTATICOS_SITE


def test_index_servido_lleva_pronto_primero_y_data_json_relativo(web_ctx):
    _, cl = listo(web_ctx, "p@x.com")
    html = cl.get("/").text
    assert re.search(r'<head>(?:(?!<script).)*?<script src="/pronto\.js\?v=[0-9a-f]{10}">', html, re.S)
