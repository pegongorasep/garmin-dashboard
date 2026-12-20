"""Mejoras R4: la copia de data.json se borra al salir, al borrar la cuenta y cuando la sesión ya no vale."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest
import sqlalchemy as sa

from ayudas import csrf_de, listo
from web.cuenta import PALABRA
from web.modelos import Sesion

SITE = Path(__file__).resolve().parent.parent / "site"
con_node = pytest.mark.skipif(not shutil.which("node"), reason="sin node")
MARCA = 'data-olvidar="1"'


def test_las_paginas_sin_sesion_piden_borrar_la_copia(web_ctx):
    anon = web_ctx.cliente()
    for ruta in ("/", "/entrar", "/salir", "/privacidad", "/instalar"):
        assert MARCA in anon.get(ruta).text, ruta
    _, cl = listo(web_ctx)
    for ruta in ("/", "/ajustes", "/notificaciones", "/salir", "/privacidad", "/instalar"):
        r = cl.get(ruta)
        assert r.status_code == 200 and MARCA not in r.text, ruta


def test_al_salir_la_pagina_siguiente_borra(web_ctx):
    _, cl = listo(web_ctx)
    r = cl.post("/salir", data={"csrf": csrf_de(cl.get("/salir").text)})
    assert r.status_code == 303 and r.headers["location"] == "/" and r.headers["clear-site-data"] == '"cache"'
    assert MARCA in cl.get("/").text


def test_sesion_vencida(web_ctx):
    _, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:
        db.execute(sa.delete(Sesion))
        db.commit()
    assert cl.get("/data.json").status_code == 401
    for ruta in ("/", "/entrar"):
        assert MARCA in cl.get(ruta).text, ruta


def test_cuenta_borrada(web_ctx):
    _, cl = listo(web_ctx)
    token = csrf_de(cl.get("/privacidad/mis-datos").text)
    mal = cl.post("/privacidad/mis-datos/borrar", data={"csrf": token, "confirmar": "no"})
    assert mal.status_code == 400 and MARCA not in mal.text
    r = cl.post("/privacidad/mis-datos/borrar", data={"csrf": token, "confirmar": PALABRA})
    assert r.status_code == 200 and MARCA in r.text
    # The native apps learn about the deletion from the signed-out page (actualizar.js calls AhiApp.sesionCerrada when data-olvidar is set).
    assert "data-olvidar" in r.text


def test_menu_de_la_app_ofrece_borrar_cuenta():
    js = (Path(__file__).resolve().parents[1] / "site" / "vistas.js").read_text()
    assert 'ui().app' in js and 'href: "/privacidad/mis-datos"' in js and "sitio.menu.borrar_cuenta" in js


# --- sw.js y actualizar.js de verdad, en node, con Cache Storage y red de mentiras
FALSOS = """
const O = "https://ahilallevas.test";
const abs = (r) => new URL(typeof r === "string" ? r : r.url, O).href;
const almacen = new Map();   // nombre -> Map(url -> respuesta)
let frenoPut = null;
const cache = (m) => ({ put: async (r, v) => { if (frenoPut) await frenoPut; m.set(abs(r), v); }, delete: async (r) => m.delete(abs(r)),
  keys: async () => [...m.keys()].map((url) => ({ url })), match: async (r) => m.get(abs(r)), add: async () => {} });
const falsa = { keys: async () => [...almacen.keys()], open: async (k) => { if (!almacen.has(k)) almacen.set(k, new Map()); return cache(almacen.get(k)); },
  delete: async (k) => almacen.delete(k),
  match: async (r, o = {}) => { for (const [k, m] of almacen) if ((!o.cacheName || o.cacheName === k) && m.has(abs(r))) return m.get(abs(r)); } };
globalThis.caches = falsa; globalThis.location = new URL(O);
const copias = () => [...almacen.values()].flatMap((m) => [...m.keys()]).map((u) => u.slice(O.length)).sort();
const respiro = () => new Promise((ok) => setImmediate(ok));
"""


def _node(js):
    return json.loads(subprocess.run(["node"], input=FALSOS + js, capture_output=True, text=True, check=True).stdout)


def _sw(js):
    arnes = """
const oyentes = {};
globalThis.self = { addEventListener: (t, f) => { oyentes[t] = f; }, location: globalThis.location };
let red = async () => resp(200);
const resp = (status) => ({ status, ok: status < 300, clone() { return this; } });
globalThis.fetch = (r) => red(r);
""" + (SITE / "sw.js").read_text(encoding="utf-8") + """
async function pedir(ruta, method = "GET") {
  let respuesta; const esperas = [];
  oyentes.fetch({ request: { method, url: O + ruta }, respondWith: (p) => { respuesta = p; }, waitUntil: (p) => esperas.push(p) });
  const r = respuesta && await respuesta;
  await Promise.all(esperas); await respiro(); await respiro();
  return { intercepto: !!respuesta, status: r ? r.status : null };
}
async function avisar(data) { const esperas = []; oyentes.message({ data, waitUntil: (p) => esperas.push(p) }); await Promise.all(esperas); }
const RUTAS = ["/data.json", "/a/3/data.json", "/i18n/es.json"];
async function llenar() { red = async () => resp(200); for (const r of RUTAS) await pedir(r); }
const sinRed = () => { red = async () => { throw new Error("sin red"); }; };
(async () => { const out = {};
"""
    return _node(arnes + js + "\nconsole.log(JSON.stringify(out)); })();")


@con_node
def test_sw_con_sesion_igual_que_antes():
    r = _sw("""
await llenar(); out.copias = copias(); sinRed(); out.sin_red = await pedir("/data.json");
red = async () => resp(500); out.falla = await pedir("/data.json"); out.tras = copias();
out.ver_salir = await pedir("/salir"); await pedir("/ajustes", "POST"); out.sigue = copias();
""")
    todas = ["/a/3/data.json", "/data.json", "/i18n/es.json"]
    assert r["copias"] == r["tras"] == r["sigue"] == todas
    assert r["sin_red"] == {"intercepto": True, "status": 200} and r["falla"]["status"] == 500
    assert r["ver_salir"]["intercepto"] is False


@con_node
@pytest.mark.parametrize("ruta,metodo", [("/salir", "POST"), ("/privacidad/mis-datos/borrar", "POST"), ("/entrar/codigo", "POST"),
                                         ("/entrar/liga/abc_-1", "POST"), ("/entrar/google/vuelta?state=a&code=b", "GET")])
def test_sw_borra_al_cambiar_la_sesion_sin_interceptar(ruta, metodo):
    r = _sw(f"await llenar(); out.p = await pedir({json.dumps(ruta)}, {json.dumps(metodo)}); out.copias = copias();")
    assert r["p"]["intercepto"] is False and r["copias"] == ["/i18n/es.json"]


@con_node
def test_sw_borra_con_401_y_404_y_con_el_aviso_de_la_pagina():
    r = _sw("""
await llenar(); red = async () => resp(404); out.p404 = await pedir("/a/3/data.json"); out.c404 = copias();
await llenar(); red = async () => resp(401); out.p401 = await pedir("/data.json"); out.c401 = copias();
sinRed(); out.despues = await pedir("/data.json");
await llenar(); await avisar("OLVIDAR"); out.aviso = copias();
""")
    assert r["p404"]["status"] == 404 and r["c404"] == ["/data.json", "/i18n/es.json"]
    assert r["p401"]["status"] == 401 and r["c401"] == r["aviso"] == ["/i18n/es.json"]
    assert r["despues"]["status"] is None   # sin red y sin copia: no queda nada que pintar


@con_node
def test_sw_lo_que_venia_en_camino_no_vuelve_a_guardarse():
    r = _sw("""
let llega; red = () => new Promise((ok) => { llega = ok; });
const lento = pedir("/data.json"); await avisar("OLVIDAR"); llega(resp(200)); out.p = await lento; out.en_red = copias();
let suelta; frenoPut = new Promise((ok) => { suelta = ok; }); red = async () => resp(200);
await pedir("/data.json"); await avisar("OLVIDAR"); suelta(); await respiro(); await respiro(); out.guardando = copias();
frenoPut = null; await pedir("/data.json"); out.nueva = copias();
""")
    assert r["p"]["status"] == 200 and r["en_red"] == [] and r["guardando"] == []
    assert r["nueva"] == ["/data.json"]   # lo pedido después del borrado sí se guarda


def _pagina(olvidar=True, con_cache=True, con_sw=True):
    return _node("""
const mensajes = [];
globalThis.document = { currentScript: { dataset: %s }, addEventListener() {} };
Object.defineProperty(globalThis, "navigator", { value: %s, configurable: true });
if (!%s) delete globalThis.caches;
almacen.set("v107", new Map([[O + "/data.json", 1], [O + "/a/3/data.json", 1], [O + "/i18n/es.json", 1]]));
""" % (json.dumps({"olvidar": "1"} if olvidar else {}),
       '{ serviceWorker: { controller: { postMessage: (m) => mensajes.push(m) }, addEventListener() {}, register: () => new Promise(() => {}) } }' if con_sw else "{}",
       json.dumps(con_cache)) + (SITE / "actualizar.js").read_text(encoding="utf-8")
        + "\nsetTimeout(() => console.log(JSON.stringify({ copias: copias(), mensajes })), 20);")


@con_node
def test_la_pagina_sin_sesion_borra_ella_misma():
    todas = ["/a/3/data.json", "/data.json", "/i18n/es.json"]
    assert _pagina() == {"copias": ["/i18n/es.json"], "mensajes": ["OLVIDAR"]}   # vale con un worker viejo: borra la página
    assert _pagina(con_sw=False) == {"copias": ["/i18n/es.json"], "mensajes": []}
    assert _pagina(con_cache=False) == {"copias": todas, "mensajes": ["OLVIDAR"]}   # sin Cache Storage no truena
    assert _pagina(olvidar=False) == {"copias": todas, "mensajes": []}


def test_menu_salir_abre_dialogo_y_la_pagina_sigue_de_respaldo():
    """The ☰ «Salir» opens a confirmation dialog in the site JS; the plain /salir page stays as the no-JS fallback."""
    from pathlib import Path
    raiz = Path(__file__).resolve().parent.parent
    js = (raiz / "site" / "vistas.js").read_text(encoding="utf-8")
    assert 'i.url === "/salir"' in js and "confirmarSalir" in js and 'fetchRed("/salir"' in js
    assert (raiz / "web" / "plantillas" / "salir.html").exists()
    css = (raiz / "site" / "componentes.css").read_text(encoding="utf-8")
    assert ".dialogo.dialogo-version" in css and "max-height: 85vh" not in css   # the update dialog must not size itself with vh
