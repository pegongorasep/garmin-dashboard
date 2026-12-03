"""W1 (carga 2): archivos con versión por contenido, caché immutable solo con la versión correcta, 304 y nada viejo."""
import re
from pathlib import Path

from ayudas import listo
from web import version

RAIZ = Path(__file__).resolve().parent.parent
GZ = {"Accept-Encoding": "gzip"}
INMUTABLE = "public, max-age=31536000, immutable"


def _versiones(html: str) -> list[str]:
    return re.findall(r'(?:src|href)="([^"]+\.(?:js|css)[^"]*)"', html)


def test_version_por_contenido_y_rutas_no_validas(tmp_path, monkeypatch):
    v = version.version_de("/app.js")
    assert re.fullmatch(r"[0-9a-f]{10}", v) and version.con_version("/app.js") == f"/app.js?v={v}"
    assert version.version_de("/estaticos/dialogos.js")
    for mala in ("/sw.js", "/manifest.webmanifest", "/icono-192.png", "/no_existe.js", "/../web/app.py", "/estaticos/../app.py",
                 "/estaticos/x/y.js", "//app.js", "app.js", "/data.json"):
        assert version.version_de(mala) is None and version.con_version(mala) == mala, mala
    # cambia con el contenido (y sin reiniciar)
    monkeypatch.setattr(version, "ESTATICOS_WEB", tmp_path)
    (tmp_path / "x.js").write_text("a")
    antes = version.version_de("/estaticos/x.js")
    (tmp_path / "x.js").write_text("bb")
    assert version.version_de("/estaticos/x.js") != antes


def test_toda_pagina_y_plantilla_versionan_cada_js_y_css(web_ctx):
    for plantilla in (RAIZ / "web" / "plantillas").glob("*.html"):
        for linea in plantilla.read_text(encoding="utf-8").splitlines():
            if re.search(r'<script src="[^"]+\.js|<link rel="stylesheet" href="[^"]+\.css', linea) or re.search(r"<script src=\"\{\{", linea):
                assert "|est" in linea, (plantilla.name, linea)
    anon = web_ctx.cliente()
    paginas = [anon.get("/entrar").text, anon.get("/instalar").text]
    _, cl = listo(web_ctx, "a@x.com")
    paginas += [cl.get("/").text, cl.get("/ajustes").text, cl.get("/plan").text, cl.get("/notificaciones").text]
    for html in paginas:
        urls = _versiones(html)
        for u in urls:
            assert re.search(r"\?v=[0-9a-f]{10}$", u), u
            ruta = u.split("?")[0]
            assert ruta.startswith("/"), u
            r = cl.get(u)
            assert r.status_code == 200 and r.headers["cache-control"] == INMUTABLE, u
    # cada archivo con una sola URL (nada se carga dos veces con otra versión)
    todas = [u for h in paginas for u in _versiones(h)]
    assert len(todas) > 10
    assert len({u.split("?")[0]: u for u in todas}) == len({u for u in todas})


def test_sitio_del_coach_y_catalogo_llevan_version_en_ruta_absoluta(web_ctx):
    _, cl = listo(web_ctx, "b@x.com")
    html = cl.get("/").text
    assert 'src="/base.js?v=' in html and 'href="/styles.css?v=' in html and 'src="/actualizar.js?v=' in html and 'src="/franja.js?v=' in html
    assert 'src="base.js"' not in html
    from web.modelos import Usuario
    db = web_ctx.sesiones()
    ident = db.query(Usuario).filter_by(correo="b@x.com").one().id
    db.close()
    propio = cl.get(f"/a/{ident}/").text
    assert 'src="/base.js?v=' in propio and 'href="/tokens.css?v=' in propio and "/actualizar.js?v=" in propio
    admin = web_ctx.cliente()
    _, adm = listo(web_ctx, "pedro@example.com")
    cat = adm.get("/diseno")
    assert cat.status_code == 200 and 'src="/catalogo.js?v=' in cat.text and 'type="module"' in cat.text and 'src="catalogo.js"' not in cat.text
    assert cat.headers["cache-control"] == "no-store"
    assert admin.get("/diseno").status_code == 404


def test_v_buena_mala_y_sin_v(web_ctx):
    cl = web_ctx.cliente()
    v = version.version_de("/app.js")
    r = cl.get(f"/app.js?v={v}", headers=GZ)
    assert r.status_code == 200 and r.headers["cache-control"] == INMUTABLE and r.headers["etag"] == f'W/"{v}"'
    assert r.headers["content-encoding"] == "gzip" and "Accept-Encoding" in r.headers["vary"]
    assert "set-cookie" not in r.headers and r.headers["x-content-type-options"] == "nosniff"
    for malo in ("/app.js", "/app.js?v=0000000000", "/app.js?v=", "/app.js?v=ZZZ", f"/app.js?v={v}x", "/app.js?x=1"):
        r = cl.get(malo)
        assert r.status_code == 200 and r.headers.get("etag") != f'W/"{v}"', malo
        assert r.headers["cache-control"] == "no-store", malo
    # estaticos de web/
    ve = version.version_de("/estaticos/paginas.css")
    assert cl.get(f"/estaticos/paginas.css?v={ve}").headers["cache-control"] == INMUTABLE
    assert cl.get("/estaticos/paginas.css").headers["cache-control"] == "no-store"
    assert cl.get("/estaticos/paginas.css?v=0000000000").headers["cache-control"] == "no-store"


def test_errores_y_no_versionados_nunca_immutable(web_ctx):
    cl = web_ctx.cliente()
    v = version.version_de("/app.js")
    for ruta in (f"/no_existe.js?v={v}", f"/estaticos/no_existe.js?v={v}", "/sw.js?v=" + v, f"/manifest.webmanifest?v={v}"):
        r = cl.get(ruta)
        assert "immutable" not in r.headers.get("cache-control", ""), ruta
        assert r.headers["cache-control"] == "no-store", ruta
    assert cl.post(f"/app.js?v={v}").headers["cache-control"] == "no-store"
    assert cl.get("/sw.js").headers["cache-control"] == "no-store"
    assert cl.get("/data.json").headers["cache-control"] == "no-store"
    assert cl.get("/").headers["cache-control"] == "no-store"
    assert cl.get("/fuentes/Lexend-latin.woff2").headers["cache-control"] == INMUTABLE


def test_304_con_etag_debil_lista_y_comodin(web_ctx):
    cl = web_ctx.cliente()
    v = version.version_de("/app.js")
    url = f"/app.js?v={v}"
    for inm in (f'W/"{v}"', f'"{v}"', f'"otro", W/"{v}"', "*"):
        r = cl.get(url, headers={"If-None-Match": inm, **GZ})
        assert r.status_code == 304 and r.content == b"", inm
        assert r.headers["cache-control"] == INMUTABLE and r.headers["etag"] == f'W/"{v}"' and "Accept-Encoding" in r.headers["vary"]
        assert "set-cookie" not in r.headers and r.headers["x-content-type-options"] == "nosniff"
    r = cl.get(url, headers={"If-None-Match": 'W/"distinto"'})
    assert r.status_code == 200 and r.content
    # con versión mala nunca 304
    assert cl.get("/app.js?v=0000000000", headers={"If-None-Match": "*"}).status_code == 200
    assert cl.get("/app.js", headers={"If-None-Match": "*"}).status_code == 200


def test_gzip_se_conserva_y_head(web_ctx):
    cl = web_ctx.cliente()
    v = version.version_de("/styles.css")
    r = cl.get(f"/styles.css?v={v}", headers=GZ)
    assert r.headers["content-encoding"] == "gzip" and r.headers["content-type"].startswith("text/css")
    sin = cl.get(f"/styles.css?v={v}", headers={"Accept-Encoding": "identity"})
    assert "content-encoding" not in sin.headers and sin.headers["etag"] == r.headers["etag"]
    h = cl.head(f"/estaticos/paginas.css?v={version.version_de('/estaticos/paginas.css')}")
    assert h.status_code in (200, 405) and h.content == b""


def test_sw_sin_version_y_no_intercepta_archivos_con_v():
    sw = (RAIZ / "site" / "sw.js").read_text(encoding="utf-8")
    assert 'VERSION = "v203"' in sw and 'url.searchParams.has("v")' in sw
    lista = sw[sw.index("const ESTATICOS"):sw.index("const PROHIBIDO")]
    assert not re.search(r"\.(js|css)\"", lista)
    assert "/i18n/es.json" in lista and "/fuentes/Lexend-latin.woff2" in lista


def test_el_pie_muestra_la_version_de_la_app_y_el_cuadro_trae_los_textos(web_ctx):
    from ayudas import nuevo
    from web import version
    v = version.version_app()
    assert v.startswith("v") and v[1:].isdigit()
    uid, cl = nuevo(web_ctx)
    h = cl.get("/cuerpo").text
    assert f"data-version-app>{v}</button>" in h and "data-cuerpo-v=" in h and "data-al-dia=" in h
    assert f"data-version-app>{v}</button>" in cl.get("/").text
