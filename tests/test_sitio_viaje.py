"""Tu viaje en el teléfono: qué sellos son nuevos, cuándo salen solas las escenas (una vez por teléfono y cuenta) y cómo se repiten, que con
una ruta en curso solo se vea esa, con «Abandonar ruta» en el ⋯, y cómo se ve el viaje sin ruta (node, DOM mínimo)."""
import json
import re
import subprocess

import pytest
from test_sitio_arte import DOM, SITE, con_node

import viaje as v
from dashboard import viaje as dashboard_viaje
from web.sitio import ESTATICOS_SITE
from web.viaje import _mapa, _ruta

TELEFONO = """
class Almacen { getItem(k) { if (globalThis.falla) throw new Error("no"); return k in this ? this[k] : null; } setItem(k, v) { this[k] = String(v); } }
globalThis.localStorage = new Almacen();
globalThis.falla = false;
let llave = 7;
const ui = () => ({ primer_inicio: llave === null ? {} : { barras: { llave } } });
T = (k, v) => k.replace("sitio.viaje.", "") + (v ? JSON.stringify(v) : "");
const sello = (id, nombre, extra = {}) => ({ id, nombre, dibujo: "faro", hecho: true, fecha: "25 nov 2026", grupo: false, grupo_nombre: "", reciente: true, reciente_regreso: true, ...extra });
const pas = (...s) => ({ hojas: [{ pais: "yucatan", sellos: s }], orden: s.map((x) => x.id) });
const conPas = (g, quien) => ({ ...g, pasaporte: pas(...g.rutas.map((x) => sello(`yucatan/${x.id}/${quien}`, x.id, { ruta: x.id }))) });
const guardado = () => (localStorage.getItem("viaje-sellos-7") === null ? null : JSON.parse(localStorage.getItem("viaje-sellos-7")));
"""


def _node(js):
    fuente = "".join((SITE / f).read_text(encoding="utf-8") for f in ("base.js", "iconos.js", "componentes.js", "componentes_nav.js", "componentes_datos.js", "componentes_grupo.js", "componentes_chat.js", "viaje_dibujos.js", "mapa_camara.js", "mapa_vida.js", "mapa_vida_yucatan.js", "mapa_vida_holanda.js", "mapa_vida_camino_primitivo.js", "viaje_mapa.js", "viaje_pasaporte.js", "viaje.js"))
    # por la entrada estándar: como argumento, en Linux no cabe más de 128 KB
    r = subprocess.run(["node", "-"], input=DOM + fuente + TELEFONO + js, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


@con_node
def test_nuevos_primera_vez_solo_los_de_hoy_y_con_registro_los_que_faltan():
    r = _node("""
const s = { a: sello("a", "A", { reciente: false }), b: sello("b", "B"), c: sello("c", "C", { reciente: false }) };
console.log(JSON.stringify([VIAJE.nuevos(["a", "b", "c"], s, null), VIAJE.nuevos(["a", "b", "c"], s, ["a"]), VIAJE.nuevos(["a", "b", "c"], s, ["a", "b", "c"]),
  VIAJE.nuevos(["a", "x"], s, [])]));
""")
    assert r == [["b"], ["b"], [], []]   # lo viejo nunca sale solo, ni con registro


@con_node
def test_llegada_pendiente_solo_la_mas_reciente_y_anota_todas():
    r = _node("""
const llega = { llegada: "llegada-x" };
const p = pas(sello("y/a/p", "Progreso", { ruta: "a", escenas: llega }), sello("y/b/g3", "Izamal", { ruta: "b", grupo: true, escenas: llega }),
  sello("y/viejo/p", "Sin escena", { ruta: "viejo", escenas: {} }));
localStorage.setItem("viaje-sellos-7", JSON.stringify([]));   // un teléfono que ya conoce la cuenta
const uno = VIAJE.llegadaPendiente(p);
const antes = guardado();   // aún no se anota: es al cerrar la escena
uno.anotar();
console.log(JSON.stringify({ cual: uno.sello.id, antes, despues: guardado(), a: localStorage["viaje-escena-7-p-a-llegada"],
  b: localStorage["viaje-escena-7-g3-b-llegada"], otra: VIAJE.llegadaPendiente(p) }));
""")
    assert r["cual"] == "y/b/g3" and r["antes"] == [] and r["despues"] == ["y/a/p", "y/b/g3", "y/viejo/p"]
    assert r["a"] == r["b"] == "1" and r["otra"] is None   # las demás quedan vistas: no salen en cadena


@con_node
def test_llegada_pendiente_respeta_lo_visto_en_el_grupo_el_telefono_nuevo_y_sin_almacenamiento():
    r = _node("""
const q = (id, ruta, extra = {}) => sello(id, ruta, { ruta, escenas: { llegada: "llegada-x" }, ...extra });
const nuevo = VIAJE.llegadaPendiente(pas(q("y/a/p", "a", { reciente: false })));   // teléfono nuevo y sello viejo: se anota sin escena
const anotado = guardado();
localStorage["viaje-escena-7-g3-b-llegada"] = "1";   // ya se vio en el mapa del grupo
const grupo = VIAJE.llegadaPendiente(pas(q("y/a/p", "a"), q("y/b/g3", "b")));
const tras = guardado();
const hoy = pas(q("y/a/p", "a"), q("y/b/g3", "b"), q("y/z/p", "z", { reciente: true }));
globalThis.falla = true; const sinLeer = VIAJE.llegadaPendiente(hoy); globalThis.falla = false;
llave = null; const sinLlave = VIAJE.llegadaPendiente(hoy); llave = 7;
const escribe = localStorage.setItem; localStorage.setItem = () => { throw new Error("lleno"); };
const sinEscribir = VIAJE.llegadaPendiente(hoy); localStorage.setItem = escribe;
localStorage.setItem("viaje-sellos-7", "{roto");   // registro roto = primera vez: solo lo de hoy o ayer
console.log(JSON.stringify({ nuevo, anotado, grupo, tras, sinLeer, sinLlave, sinEscribir, roto: VIAJE.llegadaPendiente(hoy).sello.id }));
""")
    assert r["nuevo"] is None and r["anotado"] == ["y/a/p"] and r["grupo"] is None and r["tras"] == ["y/a/p", "y/b/g3"]
    assert r["sinLeer"] is r["sinLlave"] is r["sinEscribir"] is None and r["roto"] == "y/z/p"


@con_node
def test_un_mes_de_sellos_viejos_en_un_telefono_con_registro_viejo_no_festeja_nada_y_los_anota():
    r = _node("""
const q = (id, ruta) => sello(id, ruta, { ruta, escenas: { llegada: "llegada-x" }, reciente: false });
localStorage.setItem("viaje-sellos-7", JSON.stringify(["y/ya/p"]));   // un registro que no los conoce
const out = VIAJE.llegadaPendiente(pas(q("y/a/p", "a"), q("y/b/p", "b"), q("y/ya/p", "ya")));
console.log(JSON.stringify({ out, guardado: guardado() }));
""")
    assert r["out"] is None and r["guardado"] == ["y/a/p", "y/b/p", "y/ya/p"]


# Un DOM con lo justo para pintar la tarjeta, tocar botones y salir de la pantalla.
PANTALLA = """
Object.assign(Nodo.prototype, {
  addEventListener(t, f) { ((this.oyen ||= {})[t] ||= []).push(f); },
  toca(t, ev = {}) { ((this.oyen || {})[t] || []).forEach((f) => f({ target: this, preventDefault() {}, ...ev })); },
  replaceChildren(...x) { this.hijos = x.flat().filter(Boolean); }, prepend() {}, remove() {}, showModal() {},
  close() { this.toca("close"); }, focus() { globalThis.foco = this.attrs.id || null; },
  querySelectorAll(s) { return todos(this).slice(1).filter((n) => n.attrs && (s[0] === "#" ? n.attrs.id === s.slice(1)
    : s[0] === "." ? n.classList.contains(s.slice(1)) : n.tag === s)); },
  querySelector(s) { return this.querySelectorAll(s)[0] || null; },
  contains(n) { return todos(this).includes(n); },
});
for (const [k, f] of Object.entries({ firstChild() { return this.hijos[0]; }, style() { return (this._style ||= {}); } }))
  Object.defineProperty(Nodo.prototype, k, { get: f });
Object.defineProperty(Nodo.prototype, "hidden", { get() { return "hidden" in this.attrs; }, set(si) { if (si) this.attrs.hidden = ""; else delete this.attrs.hidden; } });
globalThis.foco = null;
const crear = document.createElement;
document.createElement = (t) => { const x = crear(t); x.classList.toggle = (c, si) => x.classList[si ? "add" : "remove"](c); return x; };
const ventana = {};
globalThis.window = { addEventListener(t, f) { (ventana[t] ||= new Set()).add(f); }, removeEventListener(t, f) { (ventana[t] || new Set()).delete(f); },
  dispatchEvent() {} };
const salir = () => [...(ventana.hashchange || [])].forEach((f) => f({}));
Object.assign(document, { body: new Nodo("body"), addEventListener() {}, removeEventListener() {} });
T = (k) => k.replace("sitio.viaje.", "");
const posts = [];
let respuesta = null;   // lo que contesta el servidor al guardar; null = falla
globalThis.fetch = async (url, o) => { posts.push([url, Object.fromEntries(o.body)]);
  return respuesta ? { ok: true, json: async () => respuesta } : { ok: false, status: 500 }; };
const espera = () => new Promise((ok) => setTimeout(ok, 0));
const raiz = new Nodo("div");
const el = (id) => raiz.querySelector("#" + id);
const foto = () => ({ rutas: raiz.querySelectorAll(".v-ruta").length, accion: !!el("v-accion"), zoom: !!el("v-zoom"),
  mas: !!el("v-mas"), paneles: raiz.querySelectorAll(".v-panel").length, titulo: raiz.querySelectorAll("h2").length, sub: raiz.querySelectorAll("p").length });
const abandonar = (si) => { el("v-mas").toca("click"); el("v-abandonar").toca("click");
  const dl = document.body.hijos.at(-1); dl.querySelector(".botones").hijos[si ? 0 : 1].toca("click"); };
"""


def _datos(**extra):
    pais = v.cargar("yucatan")
    vista = {"km": 5, "pct": 10, "resumen": "r", "linea": "l", "mini": "m", "mapa_alt": "a", "personas": [], "otros": {"km": 0, "pct": 0}}
    rutas = [{**_ruta(r), "vista": vista, "en_curso": r["id"] == "izamal", "hecha": False, "recomendada": False, "avance_km": 0} for r in pais["rutas"]]
    return {"estado": "en_camino", "pais": {"id": "yucatan", "nombre": "Yucatán"}, "paises": [], "mapa": _mapa(pais),
            "ruta": next(_ruta(r) for r in pais["rutas"] if r["id"] == "izamal"), "rutas": rutas, "recomendada": "izamal", "textos": {}, **extra}


def _pantalla(js, **extra):
    return _node(PANTALLA + f"const d = {json.dumps(_datos(**extra))};\n" + js)


@con_node
def test_en_camino_solo_tu_ruta_y_abandonar_pide_confirmar_y_guarda():
    r = _pantalla("""
VIAJE.pintar(raiz, d, { csrf: "c" });
const antes = foto();
el("v-mas").toca("click");
const menu = [el("v-menu").hidden, el("v-mas").attrs["aria-expanded"], el("v-mas").attrs["aria-haspopup"], foco];
raiz.querySelector(".v-pie").toca("keydown", { key: "Escape" });
const cerrado = [el("v-menu").hidden, el("v-mas").attrs["aria-expanded"], foco];
abandonar(false);
const cancelo = [foto(), foco, posts.length];
(async () => {
  abandonar(true); await espera();
  const fallo = [foto(), foco, raiz.querySelector(".v-aviso").hijos.length > 0 || !!raiz.querySelector(".v-aviso").textContent];
  respuesta = { ...d, estado: "sin_ruta", ruta: null, rutas: d.rutas.map((x) => ({ ...x, en_curso: false, avance_km: x.id === "izamal" ? 5 : 0 })) };
  abandonar(true); await espera();
  const sin = [foto(), foco, el("v-accion").textContent];
  el("v-fila-progreso").toca("click");
  const mirando = [foto(), el("v-accion").textContent, posts.length];
  el("v-accion").toca("click"); await espera();
  console.log(JSON.stringify({ antes, menu, cerrado, cancelo, fallo, sin, mirando, posts }));
})();
""")
    solo = {"rutas": 0, "accion": False, "zoom": True, "mas": True, "paneles": 1, "titulo": 0}
    assert {k: val for k, val in r["antes"].items() if k != "sub"} == solo
    assert r["menu"] == [False, "true", "menu", "v-abandonar"] and r["cerrado"] == [True, "false", "v-mas"]
    assert r["cancelo"] == [r["antes"], "v-mas", 0]
    assert r["fallo"][1] == "v-mas" and r["fallo"][2] and r["fallo"][0]["mas"]
    sin, foco, texto = r["sin"]
    n = len(v.cargar("yucatan")["rutas"])
    assert sin["rutas"] == n == sin["paneles"] and sin["accion"] and sin["zoom"] and not sin["mas"] and sin["titulo"] == 1
    assert foco == "v-fila-izamal" and texto == "seguir_esta"
    assert r["mirando"] == [sin, "empezar_esta", 2]   # mirar otra ruta no guarda ni cambia la tarjeta
    assert r["posts"][:2] == [["/api/viaje/abandonar", {"csrf": "c", "ruta": "izamal"}]] * 2
    assert r["posts"][2] == ["/api/viaje/elegir", {"csrf": "c", "pais": "yucatan", "ruta": "progreso"}]


@con_node
def test_grupo_el_menu_y_el_boton_solo_para_quien_administra():
    r = _pantalla("""
VIAJE.pintarGrupo(raiz, { ...d, puede_elegir: false }, {});
const miembro = foto();
const suelto = { ...d, estado: "sin_ruta", ruta: null };
VIAJE.pintarGrupo(raiz, { ...suelto, puede_elegir: false }, {});
const miembroSin = foto();
let avisos = 0;
VIAJE.pintarGrupo(raiz, { ...d, puede_elegir: true }, { url: "/api/grupos/3/viaje/elegir", csrf: "c", alElegir: () => avisos++ });
const admin = foto();
respuesta = { ...suelto, puede_elegir: true };
abandonar(true);
setTimeout(() => console.log(JSON.stringify({ miembro, miembroSin, admin, sin: foto(), avisos, posts })), 0);
""")
    assert not r["miembro"]["mas"] and r["miembro"]["rutas"] == 0 and not r["miembro"]["accion"] and r["miembro"]["zoom"]
    assert r["miembroSin"]["rutas"] > 1 and not r["miembroSin"]["accion"] and not r["miembroSin"]["mas"]
    assert r["admin"]["mas"] and r["admin"]["rutas"] == 0 and r["sin"]["rutas"] > 1 and r["sin"]["accion"] and not r["sin"]["mas"]
    assert r["avisos"] == 1 and r["posts"] == [["/api/grupos/3/viaje/abandonar", {"csrf": "c", "ruta": "izamal"}]]


@con_node
def test_sin_empezar_la_fila_con_boton_y_sin_menu():
    r = _pantalla("""
VIAJE.pintar(raiz, d, {});
console.log(JSON.stringify([foto(), el("v-accion").textContent]));
""", estado="sin_empezar", ruta=None)
    assert r[0]["rutas"] > 1 and r[0]["accion"] and r[0]["zoom"] and not r[0]["mas"] and r[1] == "empezar_este"


@con_node
def test_el_selector_de_version_cambia_los_km_y_manda_la_ruta_base_con_su_version():
    r = _pantalla("""
d.rutas.forEach((x) => { x.base = x.id; x.version = "correr"; x.versiones = {
  correr: { km: x.km, linea: "linea " + x.km, etiqueta: "", resumen: "0 de " + x.km + " km", pct: 0 },
  caminar: { km: x.km / 4, linea: "linea " + x.km / 4, etiqueta: x.nombre + " · caminata", resumen: "0 de " + x.km / 4 + " km", pct: 0 } }; });
d.puede_version = true; d.version = "correr";
VIAJE.pintar(raiz, d, { csrf: "c" });
const km = () => raiz.querySelectorAll(".v-num").map((n) => n.textContent);
const etq = () => raiz.querySelectorAll(".v-version").map((n) => n.textContent);
const antes = { km: km(), etq: etq(), fotos: foto() };
const botones = raiz.querySelectorAll("button").filter((b) => b.dataset && ["correr", "caminar"].includes(b.dataset.id));
botones.find((b) => b.dataset.id === "caminar").toca("click");
const despues = { km: km(), etq: etq(), fotos: foto() };
respuesta = d;
el("v-accion").toca("click");
espera().then(() => console.log(JSON.stringify({ antes, despues, posts })));
""", estado="sin_empezar", ruta=None)
    antes, despues, posts = r["antes"], r["despues"], r["posts"]
    assert antes["fotos"] == despues["fotos"]   # picking a version never changes what is on the screen's structure
    assert all(not e for e in antes["etq"]) and all("caminata" in e for e in despues["etq"])
    assert despues["km"] != antes["km"] and len(despues["km"]) == len(antes["km"])
    assert posts[0][1]["version"] == "caminar" and posts[0][1]["ruta"] == posts[0][1]["ruta"].replace("__caminata", "")


@con_node
def test_en_modo_cambio_la_ruta_actual_dice_quedarme_y_las_otras_cambiar():
    r = _pantalla("""
d.cambio = true;
VIAJE.pintar(raiz, d, { csrf: "c" });
const textos = {};
d.rutas.forEach((x) => {
  el("v-fila-" + x.id).toca("click");
  textos[x.id] = el("v-accion").textContent;
});
console.log(JSON.stringify({ textos, actual: d.ruta.id }));
""", estado="sin_empezar")
    esperado = {k: ("quedarme_con_esta" if k == r["actual"] else "cambiar_a_esta") for k in r["textos"]}
    assert r["textos"] == esperado


@con_node
def test_el_mapa_dibuja_las_paradas_y_los_km_de_la_version_elegida():
    r = _pantalla("""
d.rutas.forEach((x) => { x.base = x.id; x.version = "correr"; x.versiones = {
  correr: { km: x.km, linea: "l", etiqueta: "", resumen: "r", pct: 0 },
  caminar: { km: 7, linea: "l", etiqueta: "e", resumen: "r", pct: 0, fila: { ...x, id: x.id + "__caminata", km: 7,
    paradas: x.paradas.map((p, i) => ({ ...p, nombre: "PARADA_CAMINATA_" + i, km: 1 + i })), vista: { ...x.vista, km: 0 } } } }; });
d.puede_version = true; d.version = "correr";
VIAJE.pintar(raiz, d, { csrf: "c" });
const mapa = () => raiz.querySelector(".v-mapa").innerHTML;
const antes = mapa();
raiz.querySelectorAll("button").find((b) => b.dataset && b.dataset.id === "caminar").toca("click");
const despues = mapa();
raiz.querySelectorAll("button").find((b) => b.dataset && b.dataset.id === "correr").toca("click");
console.log(JSON.stringify({ antes, despues, vuelta: mapa() }));
""", estado="sin_empezar", ruta=None)
    assert "PARADA_CAMINATA_" not in r["antes"] and "PARADA_CAMINATA_" in r["despues"]
    assert r["vuelta"] == r["antes"]


@con_node
def test_el_sello_de_caminata_tiene_su_color_y_su_marca_y_el_numero_sigue_igual():
    r = _node("""
const x = { hecho: true, nombre: "Progreso", dibujo: "faro", fecha: "1 dic 2026", numero: 2, estado: "hecho", tinta: "jade", nivel: 1 };
console.log(JSON.stringify([VIAJE.sello(x, 0), VIAJE.sello({ ...x, modo: "caminar" }, 0)]));
""")
    corre, camina = r
    assert "p-caminata" not in corre and "p-caminata" in camina and "var(--sello-jade)" in corre   # the ink is the level's, not the mode's
    assert "<ellipse" in camina and "M-6-4.6" in corre and "M-6-4.6" not in camina   # footprints walking, double chevron running
    assert "×2" in corre and "×2" in camina


@con_node
def test_el_corredor_corre_solo_desde_atras_de_lo_ultimo_visto():
    r = _node("""
console.log(JSON.stringify([[12, 100], [null, 100], [undefined, 100], [100, 100], [120, 5], [-3, 10], [99.99, 100], [0, 8]].map(([g, k]) => VIAJE.desdeDe(g, k))));
""")
    assert r == [12, 100, 100, 100, 5, 10, 100, 0]


@con_node
def test_los_corredores_se_suben_sobre_el_km_exacto():
    r = _node("""
globalThis.CORREDOR = { caja: (n, resto, k) => ({ x0: -22 * k, x1: 22 * k, y0: -64.4 * k, y1: 4 * k }) };
const c = VIAJE.cuerpoDe(1, 0, 0.8), p = VIAJE.piesDe(0.8);
console.log(JSON.stringify([p, VIAJE.piesDe(0.95) > p, +c.y0.toFixed(2), +c.y1.toFixed(2), c.y1 < 0]));
""")
    assert r == [14, True, -65.52, -10.8, True]


def test_el_corredor_se_pide_solo_al_abrir_tu_viaje_y_sin_colores_sueltos():
    indice = (SITE / "index.html").read_text(encoding="utf-8")
    assert 'id="dif-corredor-js" href="corredor.js"' in indice and '<script src="corredor.js"' not in indice
    assert "corredor.js" in ESTATICOS_SITE and "vestuario.js" in ESTATICOS_SITE
    assert 'id="dif-vestuario-js" href="vestuario.js"' in indice and '<script src="vestuario.js"' not in indice
    assert 'id="dif-escenas-js" href="escenas.js"' in indice and '<script src="escenas.js"' not in indice
    assert "escenas.js" in ESTATICOS_SITE and indice.index("dif-vestuario-js") < indice.index("dif-corredor-js") < indice.index("dif-escenas-js") < indice.index("dif-viaje-js")
    for nombre in ("vestuario.js", "corredor.js", "viaje_dibujos.js", "viaje_hoy.js", "escenas.js", "escenas_yucatan.js", "escenas_holanda.js", "escenas_camino_primitivo.js", "escenas_baja_california.js", "mapa_camara.js", "viaje_mapa.js", "viaje_pasaporte.js", "viaje.js"):
        assert not re.search(r"#[0-9a-fA-F]{6}\b|\brgba?\(", (SITE / nombre).read_text(encoding="utf-8")), nombre


# Las escenas se sustituyen por una libreta: qué se abre, cuándo, y cerrarlas (lo que haría escenas.js al terminar, saltar o cerrar).
LIBRETA = """
const abiertas = [];
let hay = null;
globalThis.ESCENAS = { abierta: () => !!hay, abrir(o) { if (hay) return false; hay = o; abiertas.push(o); return true; } };
const cerrar = () => { const o = hay; hay = null; o.onVisto(); if (o.onCerrar) o.onCerrar(); };
const reloj = () => new Promise((ok) => setTimeout(ok, 5));
const de = (o) => o[o.desde === "salida" ? "salida" : "llegada"];   // la escena con la que se abre
const resumen = () => abiertas.map((o) => [o.desde, de(o).id, de(o).grupo]);
const botones = () => [...new Set(raiz.querySelectorAll(".v-rep-b").map((b) => b.attrs.id))];   // aquí `innerHTML` no borra los de antes
const llego = () => !!raiz.querySelector(".v-llego");
const conEscenas = (d, ruta, escenas) => ({ ...d, rutas: d.rutas.map((x) => (x.id === ruta ? { ...x, escenas } : { ...x, escenas: x.escenas || {} })) });
const salida = { salida: "salida-merida" }, ambas = { salida: "salida-merida", llegada: "llegada-izamal" };
"""


def _escenario(js, **extra):
    return _pantalla(LIBRETA + "(async () => {" + js + "})();", **extra)


@con_node
def test_la_salida_sale_sola_una_vez_y_se_repite_desde_el_mapa():
    r = _escenario("""
const e = conEscenas(d, "izamal", salida);
VIAJE.pintar(raiz, e, {}); await reloj();
const primera = resumen(), grupo = [abiertas[0].salida.corredores, abiertas[0].salida.resto, abiertas[0].salida.nombre];
const hasta = abiertas[0].hasta;
cerrar();
const anotada = localStorage["viaje-escena-7-p-izamal-salida"];
VIAJE.pintar(raiz, e, {}); await reloj();
const despues = abiertas.length, hayBotones = botones();
el("v-rep-salida").toca("click");
const repetida = [abiertas.length, abiertas[1].volver === el("v-rep-salida")];
console.log(JSON.stringify({ primera, grupo, anotada, despues, hayBotones, repetida, hasta: [hasta, abiertas[1].hasta || null] }));
""", foto="/perfil/foto/1")
    assert r["primera"] == [["salida", "salida-merida", False]] and r["grupo"] == [[{"foto": "/perfil/foto/1"}], 0, "Izamal"]
    assert r["hasta"] == ["salida", None]   # la que sale sola no sigue a la llegada; a mano, hasta el final
    assert r["anotada"] == "1" and r["despues"] == 1 and r["hayBotones"] == ["v-rep-salida"] and r["repetida"] == [2, True]


@con_node
def test_de_lo_bloqueado_no_hay_boton_y_sin_almacenamiento_no_sale_sola():
    r = _escenario("""
VIAJE.pintar(raiz, conEscenas(d, "izamal", {}), {}); await reloj();
const bloqueada = [abiertas.length, botones()];
globalThis.falla = true;
VIAJE.pintar(raiz, conEscenas(d, "izamal", ambas), {}); await reloj();
console.log(JSON.stringify({ bloqueada, sin: [abiertas.length, botones()] }));
""")
    assert r["bloqueada"] == [0, []] and r["sin"] == [0, ["v-rep-salida", "v-rep-llegada"]]


@con_node
def test_recien_terminada_abre_la_llegada_y_luego_queda_la_pantalla_de_llegaste():
    r = _escenario("""
const q = sello("yucatan/izamal/p", "Izamal", { ruta: "izamal", km: 67, escenas: ambas });
const e = { ...conEscenas(d, "izamal", ambas), estado: "llego", pasaporte: pas(q) };
localStorage.setItem("viaje-sellos-7", "[]");
VIAJE.pintar(raiz, e, {});
const antes = llego();   // la pantalla de «llegaste» aún no tapa el mapa
await reloj();
const abre = resumen(), durante = llego();
cerrar();
const queda = [llego(), botones(), guardado()];
VIAJE.pintar(raiz, e, {}); await reloj();
console.log(JSON.stringify({ antes, abre, durante, queda, otra: [abiertas.length, llego()] }));
""")
    assert r["antes"] is False and r["abre"] == [["llegada", "llegada-izamal", False]] and r["durante"] is False
    assert r["queda"] == [True, ["v-rep-salida", "v-rep-llegada"], ["yucatan/izamal/p"]] and r["otra"] == [1, True]


@con_node
def test_si_ya_vas_en_otra_ruta_la_llegada_no_sale_sola_encima_y_la_salida_si():
    """Simulation 2: an arrival never opens by itself on top of another screen (the route picker); only the departure of the route in progress does."""
    r = _escenario("""
const q = sello("yucatan/progreso/p", "Progreso", { ruta: "progreso", km: 35, escenas: { llegada: "llegada-progreso" } });
const e = { ...conEscenas(d, "izamal", salida), pasaporte: pas(q) };
localStorage.setItem("viaje-sellos-7", "[]");
VIAJE.pintar(raiz, e, {}); await reloj();
const primero = resumen();
cerrar(); await reloj();
const sinCadena = abiertas.length;
VIAJE.pintar(raiz, e, {}); await reloj();
console.log(JSON.stringify({ primero, sinCadena, luego: resumen().slice(1) }));
""")
    assert r["primero"] == [["salida", "salida-merida", False]] and r["sinCadena"] == 1 and r["luego"] == []


@con_node
def test_grupo_cada_miembro_la_ve_una_vez_y_no_se_repite_lo_visto_en_su_pasaporte():
    r = _escenario("""
const peloton = { corredores: [{ color: 1, foto: null, mapa: true }, { color: 2, foto: "/perfil/foto/2", mapa: false }], mas: 3, mas_mapa: 4 };
const g = conPas({ ...conEscenas(d, "izamal", ambas), estado: "llego", puede_elegir: false }, "g3");
g.rutas = g.rutas.map((x) => ({ ...x, vista: { ...x.vista, peloton } }));
const ops = { url: "/api/grupos/3/viaje/elegir" };
VIAJE.pintarGrupo(raiz, g, ops); await reloj();
const abre = [resumen(), abiertas[0].llegada.corredores.map((c) => c.color), abiertas[0].llegada.resto];
cerrar();
const anotada = [localStorage["viaje-escena-7-g3-izamal-llegada"], llego(), guardado()];
VIAJE.pintarGrupo(raiz, g, ops); await reloj();
const unaVez = abiertas.length;
VIAJE.pintarGrupo(raiz, g, { url: "/api/grupos/4/viaje/elegir" });   // otro grupo, pero este sello ya salió en su viaje personal
localStorage.setItem("viaje-sellos-7", JSON.stringify(["yucatan/izamal/g5"]));
await reloj(); if (hay) cerrar();
const antes = abiertas.length;
VIAJE.pintarGrupo(raiz, g, { url: "/api/grupos/5/viaje/elegir" }); await reloj();
console.log(JSON.stringify({ abre, anotada, unaVez, repetida: abiertas.length - antes }));
""")
    assert r["abre"] == [[["llegada", "llegada-izamal", True]], ["var(--viaje-g1)", "var(--viaje-g2)"], 3]
    assert r["anotada"] == ["1", True, None] and r["unaVez"] == 1 and r["repetida"] == 0


@con_node
def test_grupo_la_ruta_que_venias_siguiendo_y_ya_cambiaron_tambien_sale():
    r = _escenario("""
const g = conPas({ ...conEscenas(conEscenas(d, "izamal", salida), "progreso", { llegada: "llegada-progreso" }), puede_elegir: false }, "g3");
localStorage["viaje-escena-7-g3-izamal-salida"] = "1";
VIAJE.pintarGrupo(raiz, g, { url: "/api/grupos/3/viaje/elegir" }); await reloj();
const sinSeguir = abiertas.length;
localStorage["viaje-km-7-g3-progreso"] = "12";
VIAJE.pintarGrupo(raiz, g, { url: "/api/grupos/3/viaje/elegir" }); await reloj();
console.log(JSON.stringify({ sinSeguir, abre: resumen() }));
""")
    assert r["sinSeguir"] == 0 and r["abre"] == [["llegada", "llegada-progreso", True]]


# El reproductor de verdad (escenas.js con corredor.js) sobre el DOM mínimo.
REPRODUCTOR = """
Nodo.prototype.appendChild = function (x) { this.append(x); return x; };
let cuadros = new Map(), n = 0, quieto = false;
globalThis.requestAnimationFrame = (f) => { cuadros.set(++n, f); return n; };
globalThis.cancelAnimationFrame = (i) => cuadros.delete(i);
globalThis.matchMedia = () => ({ matches: quieto });
let t0 = 0;
const avanza = (ms) => { for (let t = 0; t <= ms && cuadros.size; t += 60) { const [i, f] = cuadros.entries().next().value; cuadros.delete(i); f((t0 += 60)); } };
const dialogo = () => document.body.hijos.at(-1);
const boton = (id) => dialogo().querySelector("#" + id);
const letrero = () => dialogo().querySelector(".v-esc-letrero").hijos[0].textContent || "";
let vistos = 0, cierres = 0;
const o = (extra) => ({ tipo: "salida", id: "salida-merida", nombre: "Izamal", km: 67, arte: "", corredores: [{}], ...extra });
const ida = o(), vuelta = o({ tipo: "llegada", id: "llegada-izamal" });
const ruta = (extra) => ({ salida: ida, llegada: vuelta, onVisto: () => vistos++, onCerrar: () => cierres++, ...extra });
const partes = () => ["salida", "llegada", "sello"].map((p) => boton("v-esc-" + p));
const marcada = () => partes().filter((b) => b.attrs["aria-pressed"] === "true").map((b) => b.attrs.id.slice(6)).join();
const apagadas = () => partes().filter((b) => b.attrs["aria-disabled"] === "true").map((b) => b.attrs.id.slice(6));
const titulo = () => dialogo().attrs["aria-label"].split(".").at(-1);
"""


def _reproductor(js):
    fuente = "".join((SITE / f).read_text(encoding="utf-8") for f in ("base.js", "iconos.js", "componentes.js", "componentes_nav.js", "componentes_datos.js", "componentes_grupo.js", "componentes_chat.js", "corredor.js", "escenas.js"))
    r = subprocess.run(["node", "-"], input=DOM + fuente + TELEFONO.split("T = ")[0] + PANTALLA + REPRODUCTOR + js, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


@con_node
def test_el_video_corre_de_la_salida_al_sello_y_nunca_hay_dos():
    r = _reproductor("""
const si = ESCENAS.abrir(ruta()), dos = ESCENAS.abrir(ruta());
const dl = dialogo(), ve = () => [marcada(), titulo(), cuadros.size, letrero(), vistos];
const inicio = [...ve(), foco !== undefined, apagadas(), dl.querySelectorAll(".v-esc-b").length];
avanza(4500);
const arrancando = ve();
avanza(2400);
const llegando = [...ve(), dl.querySelectorAll(".v-esc-svg").length];
avanza(5600);
const sellando = ve();
avanza(9000);
const fin = ve();
boton("v-esc-llegada").toca("click");
const otraVez = ve();
boton("v-esc-sello").toca("click");
const alSello = ve();
boton("v-esc-salida").toca("click"); boton("v-esc-salida").toca("click");
const seguidos = cuadros.size;
dl.toca("close");
console.log(JSON.stringify({ si: !!si, dos, inicio, arrancando, llegando, sellando, fin, otraVez, alSello, seguidos, mismo: document.body.hijos.length,
  cerrada: [ESCENAS.abierta(), cuadros.size, vistos, cierres, (ventana.hashchange || new Set()).size] }));
""")
    assert r["si"] is True and r["dos"] is False
    assert r["inicio"] == ["salida", "esc_salida_t", 1, "", 0, True, [], 3]
    assert r["arrancando"][:3] == ["salida", "esc_salida_t", 1] and r["arrancando"][3].endswith("esc_salida") and r["arrancando"][4] == 0
    assert r["llegando"][:3] == ["llegada", "esc_llegada_t", 1] and r["llegando"][4:] == [1, 1]   # siguió sola a la llegada
    assert r["sellando"][0] == "sello" and r["sellando"][2] == 1
    assert r["fin"][:3] == ["sello", "esc_llegada_t", 0] and r["fin"][3].endswith("esc_llegada") and r["fin"][4] == 1
    assert r["otraVez"] == ["llegada", "esc_llegada_t", 1, "", 1]
    assert r["alSello"][:3] == ["sello", "esc_llegada_t", 1] and r["alSello"][3].endswith("esc_llegada")
    assert r["seguidos"] == 1 and r["cerrada"] == [False, 0, 1, 1, 0]


@con_node
def test_lo_bloqueado_sale_apagado_y_la_salida_sola_no_sigue_a_la_llegada():
    r = _reproductor("""
ESCENAS.abrir(ruta({ llegada: null }));
const sin = apagadas();
avanza(9000);
const fin = [marcada(), cuadros.size, vistos];
dialogo().toca("close");
ESCENAS.abrir(ruta({ hasta: "salida" }));
avanza(9000);
const sola = [marcada(), cuadros.size, vistos, apagadas()];
boton("v-esc-llegada").toca("click");
const aMano = [marcada(), cuadros.size];
dialogo().toca("close");
ESCENAS.abrir(ruta({ salida: null, desde: "llegada" }));
console.log(JSON.stringify({ sin, fin, sola, aMano, soloLlegada: [apagadas(), marcada()] }));
""")
    assert r["sin"] == ["llegada", "sello"] and r["fin"] == ["salida", 0, 1]
    assert r["sola"] == ["salida", 0, 2, []] and r["aMano"] == ["llegada", 1]
    assert r["soloLlegada"] == [["salida"], "llegada"]


@con_node
def test_candados_ayuda_fija_y_cierre_ya_saliste():
    r = _reproductor("""
const plazos = [];
globalThis.setTimeout = (f, ms) => { plazos.push([f, ms]); return plazos.length; };
globalThis.clearTimeout = (i) => { if (plazos[i - 1]) plazos[i - 1][0] = null; };
const ayuda = () => dialogo().querySelector(".v-esc-ayuda").textContent;
const fin = () => !dialogo().querySelector("#v-esc-fin").hidden;
const barra = () => dialogo().querySelector(".v-esc-barra").classList.contains("corre");
const sin = ruta({ llegada: null, hasta: "salida", destino: "Mérida", falta_km: 120, auto: true });
ESCENAS.abrir(sin);
const al_inicio = [ayuda(), fin(), plazos.length, apagadas()];
boton("v-esc-llegada").toca("click");
const toque = [ayuda(), marcada(), cuadros.size];
avanza(9000);
const final = [fin(), barra(), plazos.length, plazos[0] && plazos[0][1]];
const [cierra] = plazos[0];
cierra();
const cerro = [ESCENAS.abierta(), cierres];
// otro botón antes de los 8 s cancela el cierre solo
plazos.length = 0;
ESCENAS.abrir({ ...sin });
avanza(9000);
const hay = plazos.length;
boton("v-esc-llegada").toca("click");
const cancelado = plazos[0][0] === null;
dialogo().toca("close");
// repetida a mano (sin auto): tarjeta sin barrita ni cierre
plazos.length = 0;
ESCENAS.abrir(ruta({ llegada: null, destino: "Mérida" }));
avanza(9000);
const mano = [fin(), barra(), plazos.length];
dialogo().toca("close");
// con llegada y sin hasta: sin candados, renglón vacío, sin tarjeta
ESCENAS.abrir(ruta());
const abierta = [ayuda(), apagadas()];
avanza(2500);
const sigue = fin();
dialogo().toca("close");
// movimiento reducido: sin barrita pero igual se cierra
quieto = true; plazos.length = 0;
ESCENAS.abrir({ ...sin });
const quieta = [fin(), barra(), plazos.length, plazos[0][1]];
console.log(JSON.stringify({ al_inicio, toque, final, cerro, hay, cancelado, mano, abierta, sigue, quieta }));
""")
    assert r["al_inicio"] == ["esc_ayuda", False, 0, ["llegada", "sello"]]
    assert r["toque"][0] == "esc_ayuda_toque" and r["toque"][1:] == ["salida", 1]   # nada se reproduce distinto
    assert r["final"] == [True, True, 1, 8000]
    assert r["cerro"] == [False, 1]
    assert r["hay"] == 1 and r["cancelado"] is True
    assert r["mano"] == [True, False, 0]
    assert r["abierta"] == ["", []] and r["sigue"] is False
    assert r["quieta"] == [True, False, 1, 8000]


@con_node
def test_desde_afuera_se_cambia_de_ruta_en_el_mismo_dialogo():
    r = _reproductor("""
const dichas = [];
const video = ESCENAS.abrir(ruta({ alParte: (p) => dichas.push(p), arriba: h("b", { id: "arriba" }), abajo: h("b", { id: "abajo" }) }));
const dl = dialogo(), dibujo = dl.querySelector(".v-esc-svg"), extras = [!!boton("arriba"), !!boton("abajo")];
avanza(500);
video.poner({ salida: o({ nombre: "Progreso" }), llegada: null, desde: "salida" });
console.log(JSON.stringify({ extras, dichas, nueva: [dl.querySelector(".v-esc-svg") !== dibujo, dialogo() === dl, cuadros.size, marcada(), apagadas()] }));
""")
    assert r["extras"] == [True, True] and r["dichas"] == ["salida", "salida"]
    assert r["nueva"] == [True, True, 1, "salida", ["llegada", "sello"]]


@con_node
def test_cambiar_de_pantalla_la_cierra_y_con_movimiento_reducido_queda_quieta():
    r = _reproductor("""
const grupo = o({ tipo: "llegada", id: "llegada-izamal", grupo: true, corredores: [{}, {}, {}, {}, {}], resto: 3 });
ESCENAS.abrir(ruta({ llegada: grupo, desde: "llegada" }));
avanza(500);
salir();
const salio = [ESCENAS.abierta(), cuadros.size, vistos, cierres];
quieto = true;
ESCENAS.abrir(ruta({ desde: "llegada" }));
const sinMov = [cuadros.size, marcada(), letrero(), vistos];
boton("v-esc-salida").toca("click");
const aSalida = [cuadros.size, marcada(), letrero()];
dialogo().toca("close");   // Escape
console.log(JSON.stringify({ salio, sinMov, aSalida, cerrada: [ESCENAS.abierta(), cierres, vistos] }));
""")
    assert r["salio"] == [False, 0, 1, 1]
    assert r["sinMov"][:2] == [0, "llegada"] and r["sinMov"][2].endswith("esc_llegada") and r["sinMov"][3] == 2
    assert r["aSalida"][:2] == [0, "salida"] and r["aSalida"][2].endswith("esc_salida")
    assert r["cerrada"] == [False, 2, 2]


@con_node
def test_cada_lugar_puede_tener_su_fondo_y_las_demas_usan_el_generico():
    r = _reproductor("""
const colores = (e) => todos(e.svg).flatMap((x) => [x.attrs && x.attrs.fill, x.attrs && x.attrs.stroke]).filter(Boolean);
const todas = ["salida", "llegada"].map((tipo) => { const e = ESCENAS.armar(o({ tipo, id: tipo + "-ninguno", corredores: [{}, {}, {}], resto: 2, nombre: "Vuelta a la península" }));
  [0, 1000, 3000, 4200, 6100, e.dura].forEach((ms) => e.pinta(ms)); return { dura: e.dura, cruzo: e.cruzo, colores: colores(e), oculta: e.svg.attrs["aria-hidden"] }; });
const pintados = [];
ESCENAS.registrar("llegada-izamal", (svg, o) => (ms) => pintados.push([o.nombre, ms]));
ESCENAS.armar(o({ tipo: "llegada", id: "llegada-izamal" })).pinta(5);
ESCENAS.armar(o({ tipo: "llegada", id: "llegada-cancun" })).pinta(9);
console.log(JSON.stringify({ todas, pintados }));
""")
    assert [(x["dura"], x["cruzo"]) for x in r["todas"]] == [(6400, 4100), (7400, 2000)] and r["pintados"] == [["Izamal", 5]]
    for x in r["todas"]:
        assert x["oculta"] == "true" and all(c == "none" or c.startswith("var(--") for c in x["colores"]), x["colores"]


@con_node
def test_el_video_solo_trae_lo_desbloqueado():
    r = _escenario("""
VIAJE.pintar(raiz, conEscenas(d, "izamal", salida), {}); await reloj();
const bloqueada = abiertas[0].llegada;
cerrar();
const q = sello("yucatan/izamal/p", "Izamal", { ruta: "izamal", km: 67, escenas: ambas });
localStorage.setItem("viaje-sellos-7", "[]");
delete localStorage["viaje-escena-7-p-izamal-salida"];
VIAJE.pintar(raiz, { ...conEscenas(d, "izamal", ambas), estado: "llego", pasaporte: pas(q) }, {}); await reloj();
const sola = [abiertas[1].desde, abiertas[1].salida.id, abiertas[1].llegada.id, abiertas[1].hasta || null];
cerrar();
const anotadas = [localStorage["viaje-escena-7-p-izamal-llegada"], localStorage["viaje-escena-7-p-izamal-salida"] || null];
el("v-rep-salida").toca("click");
console.log(JSON.stringify({ bloqueada, sola, anotadas, repetida: [abiertas[2].desde, !!abiertas[2].llegada] }));
""")
    assert r["bloqueada"] is None
    assert r["sola"] == ["llegada", "salida-merida", "llegada-izamal", None]
    assert r["anotadas"][0] == "1" and r["anotadas"][1] != "1" and r["repetida"] == ["salida", True]


PASAPORTE = """
const hueco = (id, nombre, extra = {}) => sello(id, nombre, { ruta: id.split("/")[1], km: 35, escenas: {}, detalle: nombre, estado: "sello", ...extra });
const a = hueco("yucatan/progreso/p", "Progreso", { escenas: { llegada: "llegada-progreso" } });
const b = hueco("holanda/gouda/g3", "Gouda", { grupo: true, grupo_nombre: "Los" });
const falta = hueco("yucatan/izamal/p", "Izamal", { hecho: false, estado: "en_camino", escenas: salida });
const lejos = hueco("yucatan/campeche/p", "Campeche", { hecho: false, estado: "candado" });
const libro = (orden, hojas) => ({ ...d, pasaporte: { texto_total: "total", orden, hojas } });
const slots = () => raiz.querySelectorAll(".p-slot").map((s) => s.attrs["data-id"]);
const abrir = () => VIAJE.pintar(raiz, e, { estado: { nivel: "pasaporte" } });
localStorage.setItem("viaje-sellos-7", JSON.stringify(["yucatan/progreso/p", "holanda/gouda/g3"]));
"""


@con_node
def test_el_pasaporte_son_dos_partes_a_la_vista_mis_sellos_y_los_por_ganar():
    r = _escenario(PASAPORTE + """
const e = libro([b.id, a.id], [{ pais: "yucatan", nombre: "Yucatán", cuenta: "1 de 3", sellos: [a, falta, lejos] },
  { pais: "holanda", nombre: "Holanda", cuenta: "1 de 1", sellos: [b] }]);
abrir();
const partes = raiz.querySelectorAll(".p-sellos");
const ids = (n) => n.querySelectorAll(".p-slot").map((s) => s.attrs["data-id"]);
const antes = [ids(partes[0]), ids(partes[1]), !!el("p-todos"), !!el("p-mios"), raiz.querySelectorAll(".p-pais").length];
const altura = raiz.querySelectorAll(".p-hoja").length;
partes[1].querySelectorAll(".p-slot")[0].toca("click");
const repite = botones();
el("v-rep-salida").toca("click");
const escena = resumen().at(-1); cerrar();
console.log(JSON.stringify({ antes, altura, repite, escena, despues: raiz.querySelectorAll(".p-hoja").length }));
""")
    assert r["antes"] == [["holanda/gouda/g3", "yucatan/progreso/p"], ["yucatan/izamal/p", "yucatan/campeche/p"], False, False, 1]
    assert r["altura"] == r["despues"] == 1
    assert r["repite"] == ["v-rep-salida"] and r["escena"] == ["salida", "salida-merida", False]


@con_node
def test_el_sello_lleva_numero_y_dorado_y_tolera_claves_ausentes():
    r = _node("""
const s = (extra) => VIAJE.sello(sello("y/a/p", "A", extra), 0);
console.log(JSON.stringify([s({}), s({ numero: null, dorado: false }), s({ numero: 5 }), s({ dorado: true, numero: null }),
  s({ dorado: true, numero: 3, grupo: true }), s({ hecho: false, dorado: true, numero: 3 })]));
""")
    ve = [("p-dorado" in x, "⇄" in x, re.findall(r"×\d+", x)) for x in r]
    normal, vaiven = (False, False, []), (False, True, [])   # gold is only for a complete zone: a round trip adds the «⇄» pill
    assert ve == [normal, normal, (False, False, ["×5"]), vaiven, (False, True, ["×3"]), normal]


@con_node
def test_tocar_un_sello_dice_nombre_fecha_y_cuentas():
    r = _escenario(PASAPORTE + """
const q = { ...a, detalle: "Progreso: 35 km.", cuentas: "Hecha 2 veces" };
const e = libro([q.id, b.id], [{ pais: "yucatan", nombre: "Yucatán", cuenta: "", sellos: [q] },
  { pais: "holanda", nombre: "Holanda", cuenta: "", sellos: [b] }]);
abrir();
const dice = () => raiz.querySelector(".p-det").hijos.map((n) => [n.attrs.class, n.hijos.map((t) => t.texto || t.textContent || "").join("")]);
const etiquetas = raiz.querySelectorAll(".p-slot").map((x) => x.attrs["aria-label"]);
raiz.querySelectorAll(".p-slot")[0].toca("click");
const con = dice();
raiz.querySelectorAll(".p-slot")[1].toca("click");
console.log(JSON.stringify({ etiquetas, con, sin: dice() }));
""")
    assert r["etiquetas"] == ["Progreso: 35 km. Hecha 2 veces", "Gouda"]
    assert r["con"] == [["p-dice", "Progreso: 35 km."], ["p-cuentas", "Hecha 2 veces"]] and r["sin"] == [["p-dice", "Gouda"]]


@con_node
def test_el_pasaporte_sin_sellos_lo_dice_y_muestra_los_por_ganar():
    r = _escenario(PASAPORTE + """
const e = libro([], [{ pais: "yucatan", nombre: "Yucatán", cuenta: "0 de 2", sellos: [falta, lejos] }]);
abrir();
const vacio = todos(raiz.querySelector(".p-centro")).map((n) => n.texto || n.textContent || "").join("");
console.log(JSON.stringify({ vacio, mios: raiz.querySelectorAll(".p-sellos").length, ganar: slots() }));
""")
    assert "pas_vacio" in r["vacio"] and r["mios"] == 1 and r["ganar"] == ["yucatan/izamal/p", "yucatan/campeche/p"]


@con_node
def test_el_mapa_del_grupo_trae_mapa_y_pasaporte_con_el_del_que_mira():
    r = _escenario(PASAPORTE + """
const g = { ...d, estado: "en_camino", puede_elegir: false, personas: [], otros: { km: 0, pct: 0 }, pasaporte: { texto_total: "t", orden: [a.id],
  hojas: [{ pais: "yucatan", nombre: "Yucatán", cuenta: "", sellos: [a, falta] }] } };
const estado = { nivel: "mapa" };
VIAJE.pintarGrupo(raiz, g, { url: "/api/grupos/3/viaje/elegir", estado });
const opcion = (id) => raiz.querySelectorAll("button").find((b) => (b.dataset || {}).id === id || b.attrs["data-id"] === id);
const segmento = !!opcion("pasaporte") && !!opcion("mapa");
opcion("pasaporte").toca("click");
console.log(JSON.stringify({ segmento, nivel: estado.nivel, slots: slots(), vuelve: !!opcion("mapa") }));
""")
    assert r == {"segmento": True, "nivel": "pasaporte", "slots": ["yucatan/progreso/p", "yucatan/izamal/p"], "vuelve": True}


# ── fondos propios (escenas_yucatan.js, escenas_holanda.js, escenas_camino_primitivo.js) ──
PROPIAS = ["salida-merida", "llegada-merida", "salida-progreso", "llegada-progreso", "salida-izamal", "llegada-izamal",
           "salida-chichen_itza", "llegada-chichen_itza", "salida-campeche", "llegada-campeche",
           "salida-cancun", "llegada-cancun", "salida-bacalar", "llegada-bacalar",
           "salida-la_haya", "llegada-la_haya", "salida-keukenhof", "llegada-keukenhof",
           "salida-kinderdijk", "llegada-kinderdijk", "salida-amsterdam", "llegada-amsterdam",
           "salida-giethoorn", "llegada-giethoorn", "salida-maastricht", "llegada-maastricht", "salida-groninga", "llegada-groninga",
           "salida-oviedo", "llegada-oviedo", "salida-salas", "llegada-salas", "salida-pola_allande", "llegada-pola_allande",
           "salida-grandas", "llegada-grandas", "salida-lugo", "llegada-lugo", "salida-santiago", "llegada-santiago",
           "salida-fisterra", "llegada-fisterra"]

def _propios(js):
    fondos = "".join((SITE / n).read_text(encoding="utf-8") for n in ("escenas_yucatan.js", "escenas_holanda.js", "escenas_camino_primitivo.js"))
    return _reproductor(fondos + """
const mira = (extra) => { const e = ESCENAS.armar(o(extra)); [0, 700, 2500, 3950, 4600, 5300, 6100, e.dura].forEach((ms) => e.pinta(ms)); return e; };
const de = (e, clase) => todos(e.svg).filter((x) => x.attrs && x.attrs.class === clase);
const equis = (e) => de(e, "v-corredor").map((x) => Number(/translate\\(([-\\d.]+)/.exec(x.attrs.transform)[1]));
""" + js)


@con_node
def test_merida_y_chichen_tienen_su_fondo_con_colores_de_variables_que_existen():
    r = _propios("""
const colores = (e) => todos(e.svg).flatMap((x) => (x.attrs ? [x.attrs.fill, x.attrs.stroke, x.attrs["stop-color"]] : [])).filter(Boolean);
const m = mira({}), c = mira({ tipo: "llegada", id: "llegada-chichen_itza" });
const todas = ESCENAS.propias().map((id) => mira({ id, tipo: id.split("-")[0] }));
const palomas = de(m, "v-esc-paloma").map((x) => /translate\\(([-\\d.]+) ([-\\d.]+)/.exec(x.attrs.transform).slice(1).map(Number));
const quieta = (() => { const antes = JSON.stringify(todos(c.svg).map((x) => x.attrs)); c.pinta(c.dura); return antes === JSON.stringify(todos(c.svg).map((x) => x.attrs)); })();
console.log(JSON.stringify({ propias: ESCENAS.propias(), colores: todas.flatMap(colores), palomas, banderas: de(m, "v-esc-bandera").length,
  luces: de(c, "v-esc-luz").map((x) => Number(x.attrs.opacity)), serpiente: Number(de(c, "v-esc-serpiente")[0].attrs.opacity),
  estrellas: de(c, "v-esc-estrella").map((x) => Number(x.attrs.cy)), quieta, generica: de(mira({ id: "salida-ninguno" }), "v-esc-paloma").length }));
""")
    assert r["propias"] == PROPIAS and r["generica"] == 0 and r["quieta"]
    definidas = set(re.findall(r"--([\w-]+):", (SITE / "tokens.css").read_text(encoding="utf-8")))
    for c in r["colores"]:
        m = re.fullmatch(r"var\(--([\w-]+)\)|none|url\(#v-esc-cielo-[\w-]+\)", c)
        assert m and (not m.group(1) or m.group(1) in definidas), c
    usadas = {c[len("var(--"):-1] for c in r["colores"] if c.startswith("var(--viaje-esc-")}
    assert usadas == {d for d in definidas if d.startswith("viaje-esc-")}   # ningún color de escena sobra ni falta
    # cuadro final: las palomas ya volaron fuera, la luz bajó, la serpiente está y las estrellas quedan bajo el texto
    assert len(r["palomas"]) == 7 and all(x < -10 or x > 410 or y < -10 for x, y in r["palomas"]) and r["banderas"] == 28
    assert r["luces"] == [1] * 7 and r["serpiente"] == 1 and min(r["estrellas"]) >= 100


@con_node
def test_cada_escena_propia_pinta_se_mueve_y_su_cuadro_final_queda_quieto():
    r = _propios("""
const atributos = (e) => JSON.stringify(todos(e.svg).map((x) => x.attrs));
const sale = ESCENAS.propias().map((id) => { const tipo = id.split("-")[0], e = ESCENAS.armar(o({ id, tipo }));
  e.pinta(900); const a = atributos(e); e.pinta(4800); const b = atributos(e); e.pinta(e.dura); const fin = atributos(e); e.pinta(e.dura);
  const nums = todos(e.svg).flatMap((x) => Object.values(x.attrs || {})).map(String).filter((v) => /NaN|undefined|Infinity/.test(v));
  const ids = todos(e.svg).filter((x) => x.attrs && x.attrs.id && String(x.attrs.id).startsWith("v-esc-cielo")).map((x) => x.attrs.id);
  return { id, mueve: a !== b, quieta: fin === atributos(e), nums, ids }; });
const noche = mira({ id: "llegada-merida", tipo: "llegada" }), puerto = mira({ id: "salida-progreso" }), luz = mira({ id: "llegada-progreso", tipo: "llegada" }), amarilla = mira({ id: "salida-izamal" });
const en = (x) => /translate\\(([-\\d.]+) ([-\\d.]+)/.exec(x.attrs.transform).slice(1).map(Number);
console.log(JSON.stringify({ sale, fuegos: de(noche, "v-esc-fuego").map((x) => Number(x.attrs.opacity)), faroles: de(noche, "v-esc-farol").map((x) => Number(x.attrs.opacity)),
  pelicanos: de(puerto, "v-esc-pelicano").map(en), haz: Number(de(luz, "v-esc-haz")[0].attrs.opacity), calesa: en(de(amarilla, "v-esc-calesa")[0]),
  pajaros: de(mira({ id: "salida-chichen_itza" }), "v-esc-pajaro").map(en), ocaso: Number(de(mira({ id: "llegada-campeche", tipo: "llegada" }), "v-esc-ocaso")[0].attrs.cy),
  arcos: de(mira({ id: "llegada-izamal", tipo: "llegada" }), "v-esc-farol").map((x) => Number(x.attrs.opacity)),
  garza: en(de(mira({ id: "salida-bacalar" }), "v-esc-garza")[0]), focos: de(mira({ id: "llegada-cancun", tipo: "llegada" }), "v-esc-foco").map((x) => Number(x.attrs.opacity)),
  luciernagas: de(mira({ id: "llegada-bacalar", tipo: "llegada" }), "v-esc-luciernaga").map((x) => Number(x.attrs.opacity)),
  gotas: de(mira({ id: "salida-la_haya" }), "v-esc-gota").map((x) => [Number(x.attrs.cx), Number(x.attrs.cy)]),
  cabinas: de(mira({ id: "llegada-la_haya", tipo: "llegada" }), "v-esc-cabina").map(en), mariposas: de(mira({ id: "salida-keukenhof" }), "v-esc-mariposa").map(en),
  petalos: de(mira({ id: "llegada-keukenhof", tipo: "llegada" }), "v-esc-petalo").map(en),
  aspas: [900, 4800].map((ms) => { const e = ESCENAS.armar(o({ id: "salida-kinderdijk" })); e.pinta(ms); return de(e, "v-esc-aspas").map((x) => x.attrs.transform); }),
  ventanas: de(mira({ id: "llegada-kinderdijk", tipo: "llegada" }), "v-esc-ventana").map((x) => Number(x.attrs.opacity)),
  gansos: de(mira({ id: "llegada-kinderdijk", tipo: "llegada" }), "v-esc-ganso").map(en), bicis: de(mira({ id: "salida-amsterdam" }), "v-esc-bici").map(en),
  barca: en(de(mira({ id: "llegada-amsterdam", tipo: "llegada" }), "v-esc-barca")[0]),
  puente: de(mira({ id: "llegada-amsterdam", tipo: "llegada" }), "v-esc-foco").map((x) => Number(x.attrs.opacity)),
  patos: de(mira({ id: "salida-giethoorn" }), "v-esc-pato").map(en), batea: en(de(mira({ id: "llegada-giethoorn", tipo: "llegada" }), "v-esc-batea")[0]),
  faroles_g: de(mira({ id: "llegada-giethoorn", tipo: "llegada" }), "v-esc-farol").map((x) => Number(x.attrs.opacity)),
  barcaza: en(de(mira({ id: "salida-maastricht" }), "v-esc-barcaza")[0]), gaviotas: de(mira({ id: "salida-maastricht" }), "v-esc-gaviota").map(en),
  arcos_m: de(mira({ id: "llegada-maastricht", tipo: "llegada" }), "v-esc-arco").map((x) => Number(x.attrs.opacity)),
  faroles_m: de(mira({ id: "llegada-maastricht", tipo: "llegada" }), "v-esc-farol").map((x) => Number(x.attrs.opacity)),
  reflejos: [900, 4800].map((ms) => { const e = ESCENAS.armar(o({ id: "llegada-maastricht", tipo: "llegada" })); e.pinta(ms); return de(e, "v-esc-reflejo").map((x) => x.attrs.transform); }),
  pichones: de(mira({ id: "salida-groninga" }), "v-esc-pichon").map(en),
  campanas: [900, 4800].map((ms) => { const e = ESCENAS.armar(o({ id: "llegada-groninga", tipo: "llegada" })); e.pinta(ms); return de(e, "v-esc-campana").map((x) => x.attrs.transform); }),
  ondas: de(mira({ id: "llegada-groninga", tipo: "llegada" }), "v-esc-onda").map((x) => Number(x.attrs.opacity)) }));
""")
    assert [x["id"] for x in r["sale"]] == PROPIAS
    for x in r["sale"]:
        assert x["mueve"] and x["quieta"] and not x["nums"] and len(x["ids"]) == 1, x
    assert len({x["ids"][0] for x in r["sale"]}) == len(PROPIAS)   # ningún degradado repite id
    # cuadro final: fuegos abiertos, faroles y haz encendidos, pelícanos y pájaros en el cielo bajo el texto, el sol metiéndose en el mar
    # y la calesa arriba de donde quedan los corredores (cabezas en y = 265) y antes del letrero (x = 278)
    assert r["fuegos"] == [1] * 4 and r["faroles"] == [1] * 4 and r["haz"] == 1
    assert len(r["pelicanos"]) == 4 and all(0 < x < 270 and 110 <= y < 190 for x, y in r["pelicanos"])
    assert 66 <= r["calesa"][0] <= 218 and r["calesa"][1] <= 268
    assert len(r["pajaros"]) == 8 and all(0 < x < 400 and 105 <= y < 210 for x, y in r["pajaros"])
    assert r["ocaso"] == 240 and r["arcos"] == [1] * 7
    # la garza ya voló (bajo el texto, antes del letrero), y los focos y las luciérnagas quedan encendidos
    assert 0 < r["garza"][0] < 270 and 105 <= r["garza"][1] < 190
    assert len(r["focos"]) == 9 and min(r["focos"]) >= 0.7 and len(r["luciernagas"]) == 14 and min(r["luciernagas"]) >= 0.5
    # la fuente cae en el estanque, las cabinas giran bajo el texto, y las mariposas y los pétalos quedan en el cielo (sin tocar el texto)
    assert len(r["gotas"]) == 24 and all(90 < x < 210 and 190 <= y <= 299 for x, y in r["gotas"])
    assert len(r["cabinas"]) == 8 and all(90 < x < 230 and 110 <= y <= 240 for x, y in r["cabinas"])
    assert len(r["mariposas"]) == 7 and all(0 < x < 270 and 100 <= y < 245 for x, y in r["mariposas"])
    assert len(r["petalos"]) == 30 and all(-10 < x < 410 and 108 <= y < 310 for x, y in r["petalos"])
    # las aspas (y su reflejo) giran; las ventanas y los focos quedan encendidos; los gansos, en el cielo bajo el texto; las bicis, sobre
    # el puente, arriba de los corredores (cabezas desde y = 268) y antes del letrero; la barca, arriba de ellos y a la izquierda del sello
    antes, despues = r["aspas"]
    assert len(antes) == 6 and all(a != b for a, b in zip(antes, despues))
    assert r["ventanas"] == [1] * 8 and len(r["puente"]) == 44 and min(r["puente"]) >= 0.7
    assert len(r["gansos"]) == 7 and all(0 < x < 256 and 100 <= y < 150 for x, y in r["gansos"])
    assert len(r["bicis"]) == 3 and all(20 < x < 250 and y == 262 for x, y in r["bicis"])
    assert 170 <= r["barca"][0] <= 218 and r["barca"][1] + 13 <= 273
    # los patos y la barcaza quedan arriba de los corredores (cabezas desde y = 268) y antes del letrero (x = 278); la barca de Giethoorn,
    # además, a la izquierda del sello (x = 262); las gaviotas, en el cielo bajo el texto; arcos y faroles encendidos; el reflejo tiembla
    assert len(r["patos"]) == 4 and all(60 < x < 240 and y <= 262 for x, y in r["patos"])
    assert 150 <= r["batea"][0] <= 206 and r["batea"][1] + 11 <= 268 and r["faroles_g"] == [1] * 6
    assert r["barcaza"][0] + 76 < 270 and r["barcaza"][1] + 15 <= 268
    assert len(r["gaviotas"]) == 5 and all(0 < x < 270 and 105 <= y < 175 for x, y in r["gaviotas"])
    assert r["arcos_m"] == [0.8] * 6 and r["faroles_m"] == [1] * 7
    antes, despues = r["reflejos"]
    assert len(antes) == 49 and all(a != b for a, b in zip(antes, despues))
    # las palomas quedan en el cielo (bajo el texto, antes del letrero); las campanas se mecen y las ondas quedan a la vista
    assert len(r["pichones"]) == 7 and all(15 < x < 255 and 115 <= y < 185 for x, y in r["pichones"])
    antes, despues = r["campanas"]
    assert len(antes) == 2 and all(a != b for a, b in zip(antes, despues))
    assert len(r["ondas"]) == 3 and min(r["ondas"]) >= 0.2


@con_node
def test_las_42_escenas_de_las_ciudades_tienen_fondo_propio():
    r = _propios("console.log(JSON.stringify(ESCENAS.propias()));")
    todas = {f"{tipo}-{c['id']}" for c in v.ciudades() for tipo in ("salida", "llegada")}
    assert len(todas) == 42 and set(r) == todas and len(r) == 42


@con_node
def test_groninga_respeta_las_zonas_libres_en_todos_los_cuadros():
    r = _propios("""
const en = (x) => /translate\\(([-\\d.]+) ([-\\d.]+)/.exec(x.attrs.transform).slice(1).map(Number);
const s = ESCENAS.armar(o({ id: "salida-groninga" })), l = ESCENAS.armar(o({ id: "llegada-groninga", tipo: "llegada" }));
const pichones = [], ondas = [];
for (let ms = 0; ms <= s.dura; ms += 50) { s.pinta(ms); pichones.push(...de(s, "v-esc-pichon").map(en)); }
for (let ms = 0; ms <= l.dura; ms += 50) { l.pinta(ms); de(l, "v-esc-onda").forEach((x) => { if (x.attrs.d) ondas.push(x.attrs.d); }); }
console.log(JSON.stringify({ pichones, ondas }));
""")
    # pichones (±16 de ancho, 17 de alto): bajo el texto, antes del letrero y, mientras picotean, arriba de las cabezas (y = 265)
    assert all(0 < x - 16 and x + 16 < 270 and 100 <= y - 17 and y <= 264 for x, y in r["pichones"])
    # ondas: de cada arco, sus puntas y su punto más lejano; nada sobre el texto ni sobre el sello de arriba (x = 256)
    assert r["ondas"]
    for d in r["ondas"]:
        x0, y0, radio, y1 = (float(n) for n in re.match(r"M([\d.]+) ([\d.]+)A([\d.]+) .*? 0 0 0 [\d.]+ ([\d.]+)M", d).groups())
        assert 150 - radio >= 48 and 150 + radio <= 252 and 101.5 <= y0 < y1 <= 226 and x0 < 150


@con_node
def test_en_chichen_los_corredores_dejan_ver_la_serpiente_y_las_genericas_no_cambian():
    r = _propios("""
const sello = (e) => /translate\\(([-\\d.]+) ([-\\d.]+)/.exec(todos(e.svg).find((x) => x.attrs && x.attrs.class === "v-esc-sello").attrs.transform).slice(1).map(Number);
const ve = (id, n, resto) => { const e = mira({ tipo: "llegada", id, corredores: Array.from({ length: n }, () => ({})), resto });
  const k = Number(/scale\\(([-\\d.]+)/.exec(de(e, "v-corredor")[0].attrs.transform)[1]), c = CORREDOR.caja(n, resto, k), x = equis(e), medio = (x[0] + x.at(-1)) / 2;
  return { de: medio + c.x0, a: medio + c.x1, k, sello: sello(e) }; };
const casos = [[1, 0], [2, 0], [3, 0], [5, 0], [5, 3]];
console.log(JSON.stringify({ chichen: casos.map(([n, r]) => ve("llegada-chichen_itza", n, r)), generica: casos.map(([n, r]) => ve("llegada-ninguno", n, r)) }));
""")
    solo, *grupos = r["chichen"]
    assert solo["a"] < 98 and solo["de"] >= 6 and solo["k"] == 1.5 and solo["sello"] == [318, 300]   # antes de la lengua de la serpiente
    for g in grupos:   # el pelotón, a la derecha del ojo; el sello, arriba
        assert g["de"] >= 164.9 and g["a"] <= 394.1 and 1 < g["k"] <= 1.5 and g["sello"] == [312, 194], g
    assert [x["sello"] for x in r["generica"]] == [[318, 300], [318, 300], [318, 300], [318, 300], [312, 194]]   # 5 achocados caben junto al sello
    assert round((r["generica"][0]["de"] + r["generica"][0]["a"]) / 2) == 112 and r["generica"][-1]["k"] == 1.5


@con_node
def test_si_los_fondos_no_llegan_tu_viaje_abre_igual():
    vista = (SITE / "vista_progreso.js").read_text(encoding="utf-8")
    carga = vista[vista.index("const diferidos = {};"):vista.index("/** Abre Tu viaje")]
    js = """
let pedidos = [], falla = new Set();
const nombres = { "dif-vestuario-js": "VESTUARIO", "dif-corredor-js": "CORREDOR", "dif-viaje-dibujos-js": "DIBUJOS", "dif-escenas-js": "ESCENAS", "dif-mapa-camara-js": "MAPA_CAMARA", "dif-mapa-vida-js": "MAPA_VIDA", "dif-viaje-mapa-js": "VIAJE_MAPA", "dif-viaje-pasaporte-js": "VIAJE_PASAPORTE", "dif-viaje-orden-js": "VIAJE_ORDEN", "dif-viaje-js": "VIAJE" };
const document = { getElementById: (id) => (id === "viaje-css" || id === "dif-viaje-css" ? null : { id, getAttribute: () => id }),
  head: { append: (sc) => { pedidos.push(sc.src); setTimeout(() => { if (falla.has(sc.src)) return sc.onerror(); if (nombres[sc.src]) globalThis[nombres[sc.src]] = {}; sc.onload(); }); } } };
const h = (tag, at) => ({ ...at, remove() {} });
""" + carga + """
const una = async (...rotos) => { pedidos = []; falla = new Set(rotos); delete diferidos.viaje; for (const n of Object.values(nombres)) delete globalThis[n];
  return cargarViaje().then(() => [true, pedidos], () => [false, pedidos]); };
(async () => console.log(JSON.stringify([await una(), await una("dif-escenas-yucatan-js", "dif-escenas-holanda-js", "dif-escenas-camino-primitivo-js", "dif-escenas-baja-california-js"), await una("dif-escenas-js")])))();
"""
    r = subprocess.run(["node", "-"], input=js, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-1500:]
    bien, sin_fondos, sin_reproductor = json.loads(r.stdout)
    todos = ["dif-vestuario-js", "dif-corredor-js", "dif-viaje-dibujos-js", "dif-escenas-js", "dif-escenas-yucatan-js", "dif-escenas-holanda-js", "dif-escenas-camino-primitivo-js", "dif-escenas-baja-california-js", "dif-mapa-camara-js", "dif-mapa-vida-js", "dif-mapa-vida-yucatan-js", "dif-mapa-vida-holanda-js", "dif-mapa-vida-camino-primitivo-js", "dif-viaje-mapa-js", "dif-viaje-pasaporte-js", "dif-viaje-orden-js", "dif-viaje-js"]
    assert bien == [True, todos] and sin_fondos == [True, todos] and sin_reproductor == [False, todos[:4]]
    indice = (SITE / "index.html").read_text(encoding="utf-8")
    assert 'id="dif-escenas-yucatan-js" href="escenas_yucatan.js"' in indice and '<script src="escenas_yucatan.js"' not in indice
    assert "escenas_yucatan.js" in ESTATICOS_SITE
    assert 'id="dif-escenas-holanda-js" href="escenas_holanda.js"' in indice and '<script src="escenas_holanda.js"' not in indice
    assert "escenas_holanda.js" in ESTATICOS_SITE
    assert 'id="dif-escenas-camino-primitivo-js" href="escenas_camino_primitivo.js"' in indice and '<script src="escenas_camino_primitivo.js"' not in indice
    assert "escenas_camino_primitivo.js" in ESTATICOS_SITE
    assert 'id="dif-escenas-baja-california-js" href="escenas_baja_california.js"' in indice and '<script src="escenas_baja_california.js"' not in indice
    assert "escenas_baja_california.js" in ESTATICOS_SITE


@con_node
def test_diseno_abre_el_video_de_la_ciudad_con_flechas_y_marca_las_genericas():
    codigo = (SITE / "catalogo.js").read_text(encoding="utf-8")
    trozo = codigo[codigo.index("// Escenas de Tu viaje:"):codigo.index("// Celebraciones: la misma tarjeta")]
    ciudades = [c for c in v.ciudades() if c["id"] in ("merida", "izamal")]
    r = _node(PANTALLA + f"""
const abiertas = [], puestas = [], secciones = [];
globalThis.ESCENAS = {{ propias: () => ["salida-merida", "llegada-merida"],
  abrir: (o) => {{ abiertas.push(o); o.alParte("salida"); return {{ poner: (d) => {{ puestas.push(d); o.alParte(d.desde); }} }}; }} }};
const main = document.createElement("main");
main.dataset.ciudades = {json.dumps(json.dumps(ciudades))};
document.getElementById = () => main;
const def = (...a) => secciones.push(a.at(-1));
{trozo}
const botones = secciones[0].querySelectorAll(".cat-ciudad");
const tarjetas = botones.map((b) => [b.dataset.ciudad, b.attrs.class, b.querySelector("small") ? 1 : 0]);
botones[0].toca("click", {{ currentTarget: botones[0] }});
const o = abiertas[0], en = (s) => [o.arriba, o.abajo].map((n) => n.querySelector(s)).find(Boolean);
const ve = () => [o.arriba.querySelector("h2").textContent, en("#cat-generica").textContent, en("#cat-cuenta").textContent,
  en("#cat-ant").disabled, en("#cat-sig").disabled];
const primera = ve();
en("#cat-sig").toca("click");
const segunda = ve();
en("#cat-quien").querySelectorAll("button")[1].toca("click");
console.log(JSON.stringify({{ tarjetas, primera, segunda, abiertas: abiertas.length, o, puestas }}));
""")
    assert r["tarjetas"] == [["merida", "cat-ciudad", 1], ["izamal", "cat-ciudad generica", 1]]   # las dos reservan el renglón
    assert r["primera"] == ["Mérida", "", "1 de 2", True, False] and r["segunda"] == ["Izamal", "genérica", "2 de 2", False, True]
    o, (sigue, grupo) = r["o"], r["puestas"]
    assert r["abiertas"] == 1 and (o["salida"]["id"], o["llegada"]["id"], o["desde"]) == ("salida-merida", "llegada-merida", "salida")
    assert not o["salida"]["grupo"] and len(o["salida"]["corredores"]) == 1
    assert (sigue["salida"]["id"], sigue["desde"]) == ("salida-izamal", "salida")
    assert grupo["desde"] == "salida" and grupo["llegada"]["grupo"] and len(grupo["llegada"]["corredores"]) == 5 and grupo["llegada"]["resto"] == 3
    assert all(x["arte"] for x in (o["salida"], o["llegada"])) and "onVisto" not in o and "localStorage" not in trozo   # no se anota nada


# --- el regreso en pantalla ---------------------------------------------------------------------------------------------------
REGRESO = """
const volviendo = (d, extra = {}) => { const e = conEscenas(d, "izamal", ambas);
  e.rutas = e.rutas.map((x) => (x.id !== "izamal" ? x : { ...x, sentido: "regreso", puede_regreso: true, escenas_regreso: { salida: "salida-izamal" },
    vista: { ...x.vista, titulo: "Regreso a Mérida", pos: 0.9, mira: "izq" }, ...extra }));
  return { ...e, ruta: { ...e.ruta, sentido: "regreso" } }; };
"""


@con_node
def test_con_el_regreso_abierto_hay_dos_botones_que_mandan_el_sentido():
    r = _pantalla("""
const e = { ...d, estado: "sin_ruta", ruta: null, rutas: d.rutas.map((x) => ({ ...x, en_curso: false, puede_regreso: x.id === "izamal", hecha: x.id === "izamal",
  regreso_km: 12.6 })) };
const insignia = (id) => el("v-fila-" + id).querySelector(".v-slot").hijos.map((n) => n.hijos.map((m) => m.textContent || m.texto).join("")).join("");
const ve = () => [el("v-accion").hidden, el("v-hacer-ida").hidden, el("v-hacer-regreso").hidden];
(async () => {
  VIAJE.pintar(raiz, e, { csrf: "c" });
  const abierta = ve();
  el("v-fila-progreso").toca("click");
  const cerrada = ve();
  el("v-fila-izamal").toca("click");
  el("v-hacer-regreso").toca("click"); await espera();
  el("v-hacer-ida").toca("click"); await espera();
  VIAJE.pintar(raiz, e, { csrf: "c" });
  const insignias = [insignia("izamal"), insignia("progreso")];   // el regreso a medias se ve aunque la ida esté hecha
  VIAJE.pintarGrupo(raiz, { ...e, puede_elegir: false }, {});
  const miembro = [!!el("v-accion"), !!el("v-hacer-ida"), !!el("v-hacer-regreso")];
  VIAJE.pintarGrupo(raiz, { ...e, puede_elegir: true }, { url: "/api/grupos/3/viaje/elegir", csrf: "c" });
  el("v-hacer-regreso").toca("click"); await espera();
  VIAJE.pintar(raiz, d, {});
  console.log(JSON.stringify({ abierta, cerrada, miembro, posts, insignias, sin: !!el("v-hacer-ida") }));
})();
""")
    assert r["abierta"] == [True, False, False] and r["cerrada"] == [False, True, True]
    assert r["miembro"] == [False, False, False] and r["sin"] is False
    assert r["insignias"][0] == "guardado_regreso" and r["insignias"][1] != "guardado_regreso"
    base = {"csrf": "c", "pais": "yucatan", "ruta": "izamal"}
    assert r["posts"] == [["/api/viaje/elegir", {**base, "sentido": "regreso"}], ["/api/viaje/elegir", {**base, "sentido": "ida"}],
                          ["/api/grupos/3/viaje/elegir", {**base, "sentido": "regreso"}]]


@con_node
def test_en_el_regreso_manda_el_titulo_el_mapa_va_al_reves_y_la_salida_tiene_su_llave():
    r = _escenario(REGRESO + """
localStorage["viaje-escena-7-p-izamal-salida"] = "1";   // la de la ida ya se vio
const e = volviendo(d);
VIAJE.pintar(raiz, e, {}); await reloj();
const sale = [resumen(), abiertas[0].salida.nombre, abiertas[0].llegada];
cerrar();
const svg = raiz.querySelector(".v-mapa").innerHTML;
const lugares = [...svg.matchAll(/data-km="([^"]+)" data-nombre="([^"]+)"/g)].map((m) => [m[2], Number(m[1])]);
const textos = [raiz.querySelector(".v-etq").hijos.map((n) => n.textContent || n.texto).join(""), el("v-datos").attrs["aria-label"]];
VIAJE.pintar(raiz, e, {}); await reloj();
console.log(JSON.stringify({ sale, lugares, textos, llave: localStorage["viaje-escena-7-p-izamal-regreso-salida"], veces: abiertas.length,
  botones: botones() }));
""")
    assert r["sale"] == [[["salida", "salida-izamal", False]], "Mérida", None] and r["llave"] == "1" and r["veces"] == 1
    lugares = dict(r["lugares"])
    total = next(x for x in v.cargar("yucatan")["rutas"] if x["id"] == "izamal")["km"]
    assert lugares["Izamal"] == 0 and lugares["Mérida"] == total and r["textos"] == ["Regreso a Mérida"] * 2
    assert r["botones"] == ["v-rep-salida"]


@con_node
def test_en_el_regreso_lo_recorrido_sale_del_destino_y_avanza_sobre_la_misma_curva():
    """El corredor mira según la curva dibujada: en el regreso se usa la misma curva recorrida al revés."""
    rutas = [(p, r) for p in v.PAISES for r in v.cargar(p)["rutas"] if r["paradas"][-1]["id"] != v.cargar(p)["inicio"]["id"]]
    casos = [{"r": _ruta(r), "ini": _mapa(v.cargar(p))["inicio"]} for p, r in rutas]
    fuente = "".join((SITE / f).read_text(encoding="utf-8") for f in ("viaje_dibujos.js", "viaje_mapa.js", "viaje_pasaporte.js", "viaje.js"))
    fuente = fuente.replace("  return { W, arrastre,", "  return { alReves, proy, W, arrastre,")
    js = fuente + f"""
console.log(JSON.stringify({json.dumps(casos)}.map((c) => {{
  const pr = VIAJE_MAPA.proy([[c.ini.lon, c.ini.lat], ...c.r.paradas.map((s) => [s.lon, s.lat])], c.ini.lat, 66, 84, 50);
  const C = VIAJE_MAPA.camino(c.r, c.ini, pr), V = VIAJE_MAPA.alReves(C, c.r.km), R = c.r.km;
  return [0, 0.13, 0.5, 0.87, 1].every((f) => {{
    const k = R * f, a = V.en(k), b = C.en(R - k), previo = a.hecho[a.hecho.length - 2];
    return `${{a.q}}` === `${{b.q}}` && `${{a.hecho[0]}}` === `${{C.S[C.S.length - 1]}}` && `${{previo}}` === `${{V.S[a.j]}}`
      && `${{V.S[a.j]}}` === `${{C.S[b.j + 1]}}`;
  }});
}})));
"""
    r = subprocess.run(["node", "-"], input=DOM + js, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-1500:]
    assert casos and json.loads(r.stdout) == [True] * len(casos)


@con_node
def test_la_llegada_del_regreso_sale_aparte_de_la_ida_y_pasa_a_su_salida():
    r = _escenario(REGRESO + """
const ini = { nombre: "Mérida", dibujo: "merida" };
const q = sello("yucatan/izamal/p", "Izamal", { ruta: "izamal", km: 67, escenas: ambas, inicio: ini,
  escenas_regreso: { salida: "salida-izamal", llegada: "llegada-merida" } });
localStorage.setItem("viaje-sellos-7", JSON.stringify(["yucatan/izamal/p"]));   // la ida ya se vio
const e = { ...volviendo(d, { escenas_regreso: q.escenas_regreso }), estado: "llego", pasaporte: pas(q) };
VIAJE.pintar(raiz, e, {}); await reloj();
const abre = [resumen(), abiertas[0].llegada.nombre, abiertas[0].salida.id, abiertas[0].llegada.sello === VIAJE.dib(e.rutas.find((x) => x.id === "izamal").dibujo)];
cerrar();
const queda = [llego(), guardado(), localStorage["viaje-escena-7-p-izamal-regreso-llegada"], localStorage["viaje-escena-7-p-izamal-llegada"] || null];
VIAJE.pintar(raiz, e, {}); await reloj();
const unaVez = abiertas.length;
for (const k of Object.keys(localStorage)) delete localStorage[k];
const viejo = pas({ ...q, reciente: false, reciente_regreso: false });
const nuevo = [VIAJE.llegadaPendiente(viejo), guardado()];   // teléfono nuevo: el regreso no se celebra
console.log(JSON.stringify({ abre, queda, unaVez, nuevo }));
""")
    assert r["abre"] == [[["llegada", "llegada-merida", False]], "Mérida", "salida-izamal", True]   # cae el sello de la ruta, no el de Mérida
    todos = ["yucatan/izamal/p", "yucatan/izamal/p#regreso"]
    assert r["queda"] == [True, todos, "1", None] and r["unaVez"] == 1 and r["nuevo"] == [None, todos]


@con_node
def test_grupo_la_llegada_del_regreso_sale_aunque_la_de_ida_ya_se_vio():
    r = _escenario(REGRESO + """
localStorage["viaje-escena-7-g3-izamal-llegada"] = "1";
localStorage.setItem("viaje-sellos-7", JSON.stringify(["yucatan/izamal/g3"]));
const g = conPas({ ...volviendo(d, { escenas_regreso: { salida: "salida-izamal", llegada: "llegada-merida" } }), estado: "llego", puede_elegir: false }, "g3");
VIAJE.pintarGrupo(raiz, g, { url: "/api/grupos/3/viaje/elegir" }); await reloj();
const abre = resumen(); cerrar();
console.log(JSON.stringify({ abre, llave: localStorage["viaje-escena-7-g3-izamal-regreso-llegada"] }));
""")
    assert r == {"abre": [["llegada", "llegada-merida", True]], "llave": "1"}


@con_node
def test_el_pasaporte_repite_las_escenas_de_ida_y_de_regreso():
    r = _escenario(PASAPORTE + """
const q = { ...a, ruta: "progreso", escenas: { salida: "salida-merida", llegada: "llegada-progreso" }, inicio: { nombre: "Mérida", dibujo: "merida" },
  escenas_regreso: { salida: "salida-progreso", llegada: "llegada-merida" } };
const e = libro([q.id], [{ pais: "yucatan", nombre: "Yucatán", cuenta: "", sellos: [q] }]);
abrir();
raiz.querySelectorAll(".p-slot")[0].toca("click");
const hay = botones();
el("v-rep-llegada-regreso").toca("click");
const escena = [resumen().at(-1), abiertas.at(-1).llegada.nombre, abiertas.at(-1).salida.id]; cerrar();
console.log(JSON.stringify({ hay, escena, llave: localStorage["viaje-escena-7-p-progreso-regreso-llegada"] }));
""")
    assert r["hay"] == ["v-rep-salida", "v-rep-llegada", "v-rep-salida-regreso", "v-rep-llegada-regreso"]
    assert r["escena"] == [["llegada", "llegada-merida", False], "Mérida", "salida-progreso"] and r["llave"] == "1"


@con_node
def test_hoy_el_regreso_guarda_aparte_lo_visto():
    r = _tarjeta_hoy("""
guardado["viaje-hoy-7-progreso"] = "35";   // lo visto en la ida
VIAJE_HOY.pintar(tarjeta(), { ...viaje(5), sentido: "regreso" }, 7); ve(1);
console.log(JSON.stringify(guardado));
""")
    assert r == {"viaje-hoy-7-progreso": "35", "viaje-hoy-7-progreso-regreso": "5"}


@con_node
def test_la_tarjeta_del_grupo_dice_que_es_el_regreso():
    fuente = (SITE / "vista_grupo.js").read_text(encoding="utf-8")
    trozo = fuente[fuente.index("function tarjetaViajeGrupo"):fuente.index("function pintarGrupo(g)")]
    r = _node("const deCoach = () => false;\n" + trozo + """
const dice = (viaje) => tarjetaViajeGrupo({ viaje, grupo: { id: 3 } }).attrs["aria-label"];
console.log(JSON.stringify([["en_camino", "ida"], ["en_camino", "regreso"], ["llego", "regreso"]].map(([estado, sentido]) => dice({ estado, sentido, ruta: "M" }))));
""")
    assert [x.split(": ", 1)[1].split("{")[0] for x in r] == ["g_tarjeta_camino", "g_tarjeta_camino_regreso", "g_tarjeta_llego_regreso"]


# La tarjeta de Hoy (viaje_hoy.js) sobre un DOM mínimo: cuándo corre, qué dice y qué guarda en el teléfono.
HOY_DOM = """
const guardado = {}, ojos = [], cuadros = [];
globalThis.localStorage = { getItem: (k) => (k in guardado ? guardado[k] : null), setItem: (k, v) => { guardado[k] = String(v); } };
globalThis.requestAnimationFrame = (f) => cuadros.push(f);
globalThis.cancelAnimationFrame = () => { cuadros.length = 0; };
globalThis.IntersectionObserver = class { constructor(f) { this.f = f; this.vivo = true; ojos.push(this); } observe() {} disconnect() { this.vivo = false; } };
const U = { dist: (km) => km, total: (km) => Number(km).toFixed(0),
  cuanto: (km) => { const r = Math.abs(km) >= 10 ? Math.round(km) : Math.round(km * 10) / 10; return fmt(r, r % 1 ? 1 : 0); } };
const T = (k, v) => k.replace("sitio.viaje.hoy_", "") + (v ? " " + Object.values(v).join("|") : ""), fmt = (n, d) => Number(n).toFixed(d);
const clases = () => { const s = new Set(); return { s, add: (c) => s.add(c), toggle: (c, si) => (si ? s.add(c) : s.delete(c)) }; };
const elem = (tag) => ({ tag, attrs: {}, childNodes: [], classList: clases(), textContent: "", setAttribute(k, v) { this.attrs[k] = v; },
  appendChild(n) { this.childNodes.push(n); n.padre = this; return n; }, remove() { this.padre.childNodes = this.padre.childNodes.filter((x) => x !== this); },
  getComputedTextLength() { return this.textContent.length * 6; } });
globalThis.document = { createElementNS: (_, tag) => elem(tag), querySelector: () => null };
const posturas = [];
const CORREDOR = { monito: () => ({ coloca() {}, pose: (m) => posturas.push(m) }) };
const DIBUJOS = { dib: () => "", col: (c) => c };
const tarjeta = () => { const partes = { ".vr-dib": { ...elem("span"), clientWidth: 320, replaceChildren() { this.childNodes = []; } },
  ".vr-t": { textContent: "titulo" }, ".vr-falta": { textContent: "falta" }, ".vr-km": { textContent: "km" } };
  return { isConnected: true, partes, querySelector: (q) => partes[q] }; };
const viaje = (km) => ({ ruta_id: "progreso", ruta: "Progreso", km, total: 35, foto: null,
  lugares: [{ nombre: "Mérida", km: 0, dibujo: "merida" }, { nombre: "Dzibilchaltún", km: 17, dibujo: "templo" }, { nombre: "Progreso", km: 35, dibujo: "faro" }] });
const ve = (r) => { const o = ojos.at(-1); if (o.vivo) o.f([{ intersectionRatio: r }]); };
let reloj = 0;
const avanza = (ms, dice) => { for (let t = 0; t < ms && cuadros.length; t += 50) { reloj += 50; cuadros.shift()(reloj); if (dice) { const x = dice(); if (x) vistos.add(x); } } };
const vistos = new Set();
"""


def _tarjeta_hoy(js):
    fuente = (SITE / "viaje_hoy.js").read_text(encoding="utf-8")
    r = subprocess.run(["node", "-"], input=HOY_DOM + fuente + js, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


@con_node
def test_hoy_el_corredor_espera_a_que_lo_vean_corre_festeja_y_guarda():
    r = _tarjeta_hoy("""
guardado["viaje-hoy-7-progreso"] = "12";
const el = tarjeta(), dice = () => el.partes[".vr-falta"].textContent;
VIAJE_HOY.pintar(el, viaje(23), 7);
const antes = [dice(), cuadros.length, guardado["viaje-hoy-7-progreso"]];
ve(0.5); const a_medias = cuadros.length;
ve(1); avanza(1000, dice); ve(0.2); const pausa = [cuadros.length, guardado["viaje-hoy-7-progreso"]];
ve(1); avanza(10000, dice);
console.log(JSON.stringify({ antes, a_medias, pausa, vistos: [...vistos], fin: [el.partes[".vr-t"].textContent, dice(), el.partes[".vr-km"].textContent],
  guardado, posturas: [...new Set(posturas)], queda: [cuadros.length, ojos.at(-1).vivo] }));
""")
    assert r["antes"] == ["falta 5|Dzibilchaltún", 0, "12"] and r["a_medias"] == 0 and r["pausa"] == [0, "12"]
    assert "paso Dzibilchaltún" in r["vistos"] and "avanzo 11" in r["vistos"] and not any(x.startswith("llegaste") for x in r["vistos"])
    assert r["fin"] == ["titulo", "falta", "km"] and r["guardado"] == {"viaje-hoy-7-progreso": "23"}   # quieto: los textos de Python
    assert {"corre", "gana", "quieto"} <= set(r["posturas"]) and r["queda"] == [0, False]


@con_node
def test_hoy_with_headline_the_figures_stay_static_while_the_monito_runs():
    # the headline («te faltan 2.5 km») is static text: the footer must never count up a second, different «faltan» or «x de y km»
    r = _tarjeta_hoy("""
guardado["viaje-hoy-7-progreso"] = "12";
const el = tarjeta(), seen = new Set(), todo = () => [".vr-t", ".vr-falta", ".vr-km"].map((q) => el.partes[q].textContent).join("|");
VIAJE_HOY.pintar(el, { ...viaje(23), titular: { etiqueta: "x" } }, 7);
ve(1); avanza(10000, () => { seen.add(todo()); return null; });
console.log(JSON.stringify({ seen: [...seen], fin: todo() }));
""")
    assert r["seen"] == ["titulo|falta|km"] and r["fin"] == "titulo|falta|km"


# Tarjeta de grupo SIN monitos (Viajes): el mapa chico crece, los monitos corren y cae la cosa nueva. Se amplía el DOM mínimo con lo que eso toca.
SIN_MONITOS = """
const _clases = () => { const c = clases(); c.contains = (x) => c.s.has(x); return c; };
const caja = (extra = {}) => ({ ...elem("div"), style: {}, classList: _clases(), clientWidth: 320, addEventListener() {}, querySelectorAll: () => [],
  append() {}, get children() { return this.childNodes; }, replaceChildren(...n) { this.childNodes = n; }, ...extra });
document.createElement = (tag) => caja({ tag, tagName: tag.toUpperCase() });
const tarjetaSin = () => { const dib = caja(), el = tarjeta(); el.partes[".vr-dib"] = dib; el.querySelectorAll = () => []; return el; };
const sinMonitos = (km, extra = {}) => ({ ...viaje(km), grupo_id: 4, grupo: "Los {ruta}", monitos: false, km_antes: 17,
  paso: { cosa: "gorro", nombre: "Gorro", dato: "un dato", lugar: "Dzibilchaltún" }, ...extra });
const globos = (el) => el.partes[".vr-dib"].childNodes.filter((n) => n.className === "vr-globo vr-globo-der" || n.className === "vr-globo vr-globo-izq");
"""


@con_node
def test_hoy_grupo_sin_km_nuevos_pero_con_cosa_sin_ver_crece_y_la_cae_una_sola_vez():
    r = _tarjeta_hoy(SIN_MONITOS + """
guardado["viaje-hoy-7-g4-progreso"] = "23";   // los km ya los vio en este teléfono: no hay km nuevos
const el = tarjetaSin();
VIAJE_HOY.pintar(el, sinMonitos(23), 7); ve(1);
const dib = el.partes[".vr-dib"];
const arranca = [cuadros.length, dib.style.height];
avanza(20000);
const final = { globos: globos(el).length, cosa: guardado["viaje-cosa-7-gorro"], crecida: dib.style.height };
dib.childNodes.filter((n) => n.className && n.className.startsWith("vr-globo")).forEach((g) => g.remove());
const otra = tarjetaSin();
VIAJE_HOY.pintar(otra, sinMonitos(23), 7); ve(1); avanza(20000);   // la cosa ya está marcada: nada
console.log(JSON.stringify({ arranca, final, otra: [cuadros.length, globos(otra).length, otra.partes[".vr-dib"].style.height || ""] }));
""")
    assert r["arranca"][0] == 1 and r["arranca"][1] == "118px"   # empezó a crecer y a correr
    assert r["final"] == {"globos": 1, "cosa": "1", "crecida": "118px"}   # el globito salió y el mapa sigue crecido hasta cerrarlo
    assert r["otra"] == [0, 0, ""]


@con_node
def test_hoy_grupo_el_mapa_crece_para_que_quepa_el_globito_y_vuelve_al_cerrarlo():
    r = _tarjeta_hoy(SIN_MONITOS + """
const base = document.createElement;
const clics = [];
document.createElement = (tag) => { const e = base(tag); e.offsetHeight = 180; e.offsetTop = 4; e.addEventListener = (n, f) => { if (n === "click") clics.push(f); }; return e; };
guardado["viaje-hoy-7-g4-progreso"] = "23";
const el = tarjetaSin();
VIAJE_HOY.pintar(el, sinMonitos(23), 7); ve(1); avanza(20000);
const dib = el.partes[".vr-dib"], g = globos(el)[0];
const abierto = [dib.style.height, globos(el).length];
g.padre = dib; clics.at(-1)(); avanza(2000);
console.log(JSON.stringify({ abierto, cerrado: dib.style.height || "" }));
""")
    assert r["abierto"][1] == 1 and int(r["abierto"][0][:-2]) >= 184   # the whole globito fits inside the grown map
    assert r["cerrado"] == ""


# Un viaje de grupo: la misma tarjeta con el pelotón de verdad (corredor.js) en lugar del corredor suelto.
GRUPO = """
const puestos = [], listas = [];
const real = CORREDOR_REAL.peloton;
CORREDOR.caja = CORREDOR_REAL.caja;
CORREDOR.peloton = (_, lista, resto) => { listas.push([lista, resto]); return { coloca: (x) => puestos.push(x), pose: (m) => posturas.push(m) }; };
const deGrupo = (km, n = 3) => ({ ...viaje(km), grupo_id: 4, grupo: "Los {ruta}",
  corredores: [{ foto: "/perfil/foto/1", color: 2 }, { foto: null, color: 1 }, { foto: null, color: 3 }].slice(0, n) });
"""


def _tarjeta_grupo(js):
    mono = (SITE / "corredor.js").read_text(encoding="utf-8").replace("const CORREDOR = ", "const CORREDOR_REAL = ")
    return _tarjeta_hoy(mono + GRUPO + js)


@con_node
def test_hoy_el_grupo_corre_en_peloton_con_quien_mira_al_frente_y_su_propia_llave():
    r = _tarjeta_grupo("""
guardado["viaje-hoy-7-progreso"] = "35";   // lo visto en el viaje personal
guardado["viaje-hoy-7-g4-progreso"] = "12";
const el = tarjeta(), dice = () => el.partes[".vr-falta"].textContent;
VIAJE_HOY.pintar(el, deGrupo(23), 7); ve(1);
const titulos = new Set();
avanza(10000, () => { titulos.add(el.partes[".vr-t"].textContent); return dice(); });
VIAJE_HOY.pintar(tarjeta(), { ...deGrupo(5), sentido: "regreso" }, 7); ve(1);
console.log(JSON.stringify({ lista: listas[0], vistos: [...vistos], titulos: [...titulos], guardado }));
""")
    assert r["lista"] == [[{"foto": None, "color": "g3"}, {"foto": None, "color": "g1"},
                          {"foto": "/perfil/foto/1", "color": "g2"}], 0]
    assert "g_paso Dzibilchaltún" in r["vistos"] and "g_avanzo 11" in r["vistos"]
    assert "g_t Los {ruta}|Progreso" in r["titulos"]
    assert r["guardado"] == {"viaje-hoy-7-progreso": "35", "viaje-hoy-7-g4-progreso": "23", "viaje-hoy-7-g4-progreso-regreso": "5"}


@con_node
@pytest.mark.parametrize("n", [1, 2, 3])
def test_hoy_el_peloton_no_se_sale_de_la_tarjeta_y_el_piquito_apunta_al_km(n):
    r = _tarjeta_grupo("""
const busca = (x, f, g = []) => { if (f(x)) g.push(x); (x.childNodes || []).forEach((h) => busca(h, f, g)); return g; };
let el; const orillas = [];
for (const km of [0, 35]) {
  el = tarjeta(); const hijos = el.partes[".vr-dib"]; hijos.appendChild = elem("x").appendChild;
  VIAJE_HOY.pintar(el, deGrupo(km, %d), 7);
  const marca = busca(hijos, (x) => x.tag === "circle" && x.attrs.r === 6)[0], puntos = busca(hijos, (x) => x.attrs && x.attrs.class === "vr-punto");
  orillas.push([puestos.at(-1), marca.attrs.cx, puntos.map((p) => p.classList.s.has("si"))]);
}
const c = CORREDOR.caja(%d, 0, 0.62, 27);
console.log(JSON.stringify({ orillas, caja: [c.x0, c.x1] }));
""" % (n, n))
    (inicio, m0, p0), (meta, m1, p1) = r["orillas"]
    assert inicio + r["caja"][0] >= 0 and meta + r["caja"][1] <= 320   # quienes corren no se salen de la tarjeta
    assert m0 == 18 and m1 == 320 - 18   # el punto del km exacto: en la salida y en la meta
    assert p0 == [True, False, False] and p1 == [True, True, True]   # los puntos de las ciudades ya pasadas se encienden


@con_node
def test_hoy_el_grupo_festeja_la_llegada_en_plural():
    r = _tarjeta_grupo("""
guardado["viaje-hoy-7-g4-progreso"] = "29";
const el = tarjeta(), dice = () => el.partes[".vr-falta"].textContent;
VIAJE_HOY.pintar(el, deGrupo(35), 7); ve(1); avanza(20000, dice);
console.log(JSON.stringify([...vistos]));
""")
    assert "g_llegaron Progreso" in r and not any(x.startswith("llegaste") for x in r)


@con_node
def test_la_tarjeta_lineal_en_la_pagina_del_grupo():
    app = (SITE / "app.js").read_text(encoding="utf-8")
    grupos = (SITE / "vista_grupo.js").read_text(encoding="utf-8")
    trozo = (app[app.index("/** El renglón de abajo de la tarjeta"):app.index("/** La cuenta para `NOTIF`")]
             + grupos[grupos.index("/** El viaje del grupo en su p"):grupos.index("/** Los monitos grandes")])
    r = _node("""
(() => {
let coach = "", UI = {};
const ui = () => UI, deCoach = () => coach, T = (k, v) => k.replace("sitio.", "") + (v ? " " + Object.values(v).join("|") : ""), fmt = (n) => String(n);
const DS = { ico: (n) => "ico-" + n, globito: (o) => ({ globito: o.n }) };
const h = (tag, at, ...hijos) => ({ tag, at, hijos: hijos.flat().filter(Boolean) });
""" + trozo + """
UI = { viajes_grupo: [{ ruta: "Mérida", sentido: "ida", km: 5, total: 35, pct: 62.4, estado: "en_camino", grupo_id: 3, grupo: "Los" }] };
coach = "";
const g = (id, viaje, admin) => ({ grupo: { id }, viaje, admin });
const pag = tarjetaViajeGrupo(g(3, null, false));
const sinRuta = (v, a) => { const t = tarjetaViajeGrupo(g(7, v, a)); return [t.at.href, t.at.class, t.hijos.map((c) => c.hijos[0] || c)]; };
const texto = (t) => JSON.stringify(t.hijos);
console.log(JSON.stringify({
  pag: [pag.at.href, pag.hijos[0].hijos[0].hijos[0], pag.hijos.at(-1).hijos[0]],
  admin: texto(tarjetaViajeGrupo(g(7, { estado: "sin_empezar" }, true))), admin_href: tarjetaViajeGrupo(g(7, { estado: "sin_ruta" }, true)).at.href,
  otros: texto(tarjetaViajeGrupo(g(7, null, false))), otros_href: tarjetaViajeGrupo(g(7, null, false)).at.href || null, otros_etiqueta: tarjetaViajeGrupo(g(7, { estado: "sin_ruta" }, false)).at.class,
  viejo: tarjetaViajeGrupo(g(7, { estado: "llego", ruta: "Izamal", sentido: "ida" }, false)).at.href }));
})();
""")
    assert r["pag"] == ["#juntos/3/viaje", "viaje.hoy_gc_t Mérida", "viaje.hoy_mapa"]   # la tarjeta lineal, sin repetir el nombre del grupo, con su renglón de pie
    assert "viaje.g_elegir" in r["admin"] and r["admin_href"] == "#juntos/7/viaje"
    assert "viaje.g_sin_ruta_otros" in r["otros"] and "g_elegir" not in r["otros"] and r["otros_href"] is None and "viaje-hoy" in r["otros_etiqueta"]
    assert r["viejo"] == "#juntos/7/viaje"


@con_node
def test_hoy_si_ya_corrio_en_la_otra_vista_se_queda_quieto():
    r = _tarjeta_hoy("""
guardado["viaje-hoy-7-progreso"] = "5";
VIAJE_HOY.pintar(tarjeta(), viaje(23), 7);   // pintada antes (escondida): iba a correr
guardado["viaje-hoy-7-progreso"] = "23";     // la otra ya corrió
ve(1);
console.log(JSON.stringify([cuadros.length, ojos.at(-1).vivo, posturas.at(-1)]));
""")
    assert r == [0, False, "quieto"]


@con_node
def test_hoy_en_la_meta_festeja_mas_y_sin_km_nuevos_se_queda_quieto():
    r = _tarjeta_hoy("""
guardado["viaje-hoy-7-progreso"] = "29";
const el = tarjeta(), dice = () => el.partes[".vr-falta"].textContent;
VIAJE_HOY.pintar(el, viaje(35), 7);
ve(1); avanza(20000, dice);
const llegada = [...vistos];
vistos.clear(); posturas.length = 0;
const otra = tarjeta();
VIAJE_HOY.pintar(otra, viaje(35), 7); ve(1);
const quieto = [cuadros.length, [...new Set(posturas)]];
delete guardado["viaje-hoy-7-progreso"];
VIAJE_HOY.pintar(tarjeta(), viaje(23), 7); const primera = cuadros.length; ve(1);
const sin_llave = ojos.length; VIAJE_HOY.pintar(tarjeta(), viaje(30), undefined);
console.log(JSON.stringify({ llegada, quieto, primera, guardado, sin_llave: ojos.length - sin_llave }));
""")
    assert "llegaste Progreso" in r["llegada"] and not any(x.startswith("avanzo") for x in r["llegada"])
    assert r["quieto"] == [0, ["gana"]]   # ya visto: en la meta con los brazos arriba, sin correr
    assert r["primera"] == 0 and r["guardado"] == {"viaje-hoy-7-progreso": "23"}   # la primera vez no corre; queda anotado al verlo
    assert r["sin_llave"] == 0



@con_node
def test_monitos_del_grupo_pinta_los_que_manda_python_y_bailan_al_tocar():
    fuente = (SITE / "vista_grupo.js").read_text(encoding="utf-8")
    trozo = fuente[fuente.index("const MONITO_CAJA"):fuente.index("function pintarGrupo(g)")]
    js = """
const poses = [], cuadros = [];
let ms = 0;
const nodo = (tag) => ({ tag, attrs: {}, hijos: [], oye: {}, style: {}, offsetLeft: 40, offsetWidth: 60, classList: { toggle() {}, remove() {} }, setAttribute(k, v) { this.attrs[k] = v; },
  addEventListener(e, f) { this.oye[e] = f; }, querySelector() { return null; } });
globalThis.window = globalThis;
globalThis.document = { createElementNS: (_, t) => nodo(t), getElementById: () => ({}) };
globalThis.requestAnimationFrame = (f) => { cuadros.push(f); return cuadros.length; };
globalThis.performance = { now: () => ms };
const h = (tag, at, ...hijos) => ({ ...nodo(tag), attrs: at, hijos: hijos.flat() });
const menus = [];
const DS = { tarjeta: (o, ...hijos) => ({ titulo: o.titulo, hijos }), menuChico: (ancla, ops, o) => { menus.push({ ancla, ops, o }); return {}; } };
globalThis.localStorage = { d: {}, getItem(k) { return this.d[k] || null; }, setItem(k, v) { this.d[k] = v; } };
const T = (k, v) => k + (v ? " " + Object.values(v).join("|") : "");
const CORREDOR = { monito: (svg, q) => { svg.quien = q; return { pose: (m) => poses.push(m) }; } };
const pedirGuion = () => Promise.resolve();
const hayViaje = () => true, ui = () => ({ viajes_grupo: [{ grupo_id: 5, zona: "holanda" }] });
globalThis.location = { hash: "" };
""" + trozo + """
const t = tarjetaMonitosGrupo({ monitos: [{ nombre: "Ana", foto: "/perfil/foto/1", color: 2, yo: false }, { nombre: "Beto", foto: null, color: 1, yo: true }] });
const botones = t.hijos[0].hijos;
setTimeout(() => {
  const lejos = botones.map((b) => b.hijos[0].style.transform);
  cuadros.shift()(ms += 100);
  const corriendo = botones.map((b) => b.hijos[0].style.transform);
  botones[0].oye.click();   // mientras llegan, tocar no hace nada
  while (cuadros.length) cuadros.shift()(ms += 100);
  const llegaron = [...poses], quietos = botones.map((b) => b.hijos[0].style.transform);
  botones[0].oye.click();
  while (cuadros.length) cuadros.shift()(ms += 100);
  const salida = { titulo: t.titulo, nombres: botones.map((b) => b.hijos[2].hijos[0]), aria: botones[0].attrs["aria-label"],
    caras: botones.map((b) => b.hijos[0].quien), lejos, corriendo, llegaron, quietos, baile: poses.slice(llegaron.length), vacio: tarjetaMonitosGrupo({}) };
  const antes = poses.length, suyo = tarjetaMonitosGrupo({ grupo: { id: 5 }, monitos: [{ nombre: "Beto", foto: null, color: 1, yo: true }] }).hijos[0].hijos[0];
  const marca = suyo.hijos[1];
  suyo.oye.click();   // tu monito abre un menú chico (no navega ni baila): Ver mi monito · Bailar
  const m = menus[0], antesHash = location.hash;
  m.ops[0].alElegir();
  console.log(JSON.stringify({ ...salida, abre: [location.hash, suyo.attrs["aria-label"], poses.length - antes], menu: [menus.length, m.ops.map((o) => o.texto), antesHash, m.ancla === suyo, suyo.attrs["aria-haspopup"]],
    marca: [marca.attrs.class, localStorage.getItem("monito-menu-visto")], ajeno: botones[0].attrs["aria-haspopup"] || null }));
}, 0);
"""
    r = subprocess.run(["node", "-"], input=js, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-1500:]
    r = json.loads(r.stdout)
    assert r["titulo"] == "sitio.gr.monitos" and r["nombres"] == ["Ana", "sitio.gr.monito_tu"] and r["aria"] == "sitio.gr.monito_baila Ana"
    assert r["abre"] == ["#monito/holanda", "sitio.monito.menu_etq", 0]   # el tuyo no baila ni navega al tocarlo: abre el menú, y «Ver mi monito» va a Mi monito
    assert r["menu"] == [1, ["sitio.monito.menu_ver", "sitio.monito.menu_bailar"], "", True, "menu"] and r["ajeno"] is None   # los demás siguen bailando, sin menú
    assert r["marca"][0].startswith("gm-mas") and r["marca"][1] == "1"   # la marca «⋯» está siempre; el primer toque anota que ya la vieron
    assert r["caras"] == [{"foto": "/perfil/foto/1", "color": "var(--viaje-g2)"}, {"foto": None, "color": "var(--viaje-g1)"}]
    assert r["lejos"] == ["translateX(-200vw)"] * 2 and all(x.startswith("translateX(-") for x in r["corriendo"]) and r["quietos"] == ["", ""]
    assert "corre" in r["llegaron"] and r["llegaron"][-1] == "quieto" and r["llegaron"].count("quieto") == 6 and {"gana", "festeja"} <= set(r["llegaron"])   # parados al cargar y al llegar, y los dos bailan al llegar (el básico, sin `baile`)
    assert {"gana", "festeja"} <= set(r["baile"]) and "corre" not in r["baile"] and r["baile"][-1] == "quieto"
    assert r["vacio"] is None


@con_node
def test_monitos_del_grupo_bailan_su_baile_en_su_sitio_todos_a_la_vez_al_llegar():
    fuente = (SITE / "vista_grupo.js").read_text(encoding="utf-8")
    trozo = fuente[fuente.index("const MONITO_CAJA"):fuente.index("function pintarGrupo(g)")]
    js = """
const llamadas = [], cuadros = [];
let ms = 0;
const nodo = (tag) => ({ tag, attrs: {}, hijos: [], oye: {}, style: {}, offsetLeft: 40, offsetWidth: 60, classList: { toggle() {}, remove() {} }, setAttribute(k, v) { this.attrs[k] = v; },
  addEventListener(e, f) { this.oye[e] = f; }, querySelector() { return null; } });
globalThis.window = globalThis;
globalThis.document = { createElementNS: (_, t) => nodo(t), getElementById: () => null };
globalThis.requestAnimationFrame = (f) => { cuadros.push(f); return cuadros.length; };
globalThis.performance = { now: () => ms };
const h = (tag, at, ...hijos) => ({ ...nodo(tag), attrs: at, hijos: hijos.flat() });
const DS = { tarjeta: (o, ...hijos) => ({ titulo: o.titulo, hijos }), menuChico: () => ({}) };
globalThis.localStorage = { getItem: () => "1", setItem() {} };
const T = (k) => k;
const CORREDOR = { monito: () => ({ pose() {} }) };
const fines = [];
const BAILES = { yucatan: {}, animar: (mono, svg, zona, nivel, o) => { llamadas.push([zona, nivel, o.enSitio, !!o.quieto, cuadros.length]); fines.push(o.alTerminar); return () => {}; } };
const pedirGuion = () => Promise.resolve();
const hayViaje = () => true, ui = () => ({ viajes_grupo: [] });
globalThis.location = { hash: "" };
""" + trozo + """
const t = tarjetaMonitosGrupo({ monitos: [{ nombre: "Ana", foto: null, color: 2, yo: false, baile: { zona: "yucatan", nivel: 2 } },
  { nombre: "Beto", foto: null, color: 1, yo: false, baile: { zona: "yucatan", nivel: 3 } }, { nombre: "Carla", foto: null, color: 3, yo: false, baile: { zona: "marte", nivel: 1 } }] });
const botones = t.hijos[0].hijos;
setTimeout(() => {
  while (cuadros.length) cuadros.shift()(ms += 100);
  const alLlegar = llamadas.map((x) => x.slice());
  fines.forEach((f) => f());
  botones[1].oye.click();
  console.log(JSON.stringify({ alLlegar, tras: llamadas.length }));
}, 0);
"""
    r = subprocess.run(["node", "-"], input=js, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-1500:]
    r = json.loads(r.stdout)
    # the two with a known dance start in the same instant (no frame between them) and on the spot; the one with an unknown zone falls back to the basic dance
    assert [x[:4] for x in r["alLlegar"]] == [["yucatan", 2, True, False], ["yucatan", 3, True, False]] and r["alLlegar"][0][4] == r["alLlegar"][1][4]
    assert r["tras"] == 3   # tapping plays that person's own dance again


@con_node
def test_lugar_libre_arriba_si_se_puede_y_si_no_a_un_lado_o_abajo_y_sin_lugar_null():
    r = _node("""
const c = { x0: -22, x1: 22, y0: -52, y1: 4 }, pies = 14, sin = [], L = VIAJE.lugarLibre;
const id = (q) => (q ? q.id : null);
const arriba = L([200, 200], c, pies, sin, []);
const ciudad = L([200, 200], c, pies, [{ x0: 170, x1: 230, y0: 120, y1: 180 }], []);   // un dibujo encima
const borde = L([200, 40], c, pies, [], []);   // arriba se sale del mapa: se baja
const lleno = L([200, 200], c, pies, [{ x0: 0, x1: 400, y0: 0, y1: 390 }], []);
const camino = L([200, 200], c, pies, [], [[200, 160]]);   // un punto del camino arriba cuenta; los de junto al punto propio no
const junto = L([200, 200], c, pies, [], [[205, 195]]);
console.log(JSON.stringify({ arriba, ciudad: id(ciudad), cx: ciudad && ciudad.x, borde: id(borde), by: borde && borde.y, lleno, camino: id(camino), junto: id(junto) }));
""")
    assert r["arriba"] == {"id": "arriba", "x": 200, "y": 186, "n": 0}
    assert r["ciudad"] not in (None, "arriba") and r["lleno"] is None
    assert r["borde"] not in (None, "arriba") and r["by"] > 40 - 14
    assert r["camino"] != "arriba" and r["junto"] == "arriba"


@con_node
def test_el_panel_del_pasaporte_se_abre_y_se_esconde_al_tocar_otra_vez():
    r = _escenario(PASAPORTE + """
const e = libro([], [{ pais: "yucatan", nombre: "Yucatán", cuenta: "", sellos: [falta, lejos] }]);
abrir();
const hay = () => raiz.querySelectorAll(".p-det").length;
const s = raiz.querySelectorAll(".p-slot");
const antes = hay(); s[0].toca("click"); const uno = hay(); s[1].toca("click"); const otro = hay(); s[1].toca("click");
console.log(JSON.stringify([antes, uno, otro, hay()]));
""")
    assert r == [0, 1, 1, 0]


@con_node
def test_pasaporte_con_la_barra_nueva_solo_pone_por_ganar_lo_que_va_en_camino_y_pliega_el_resto():
    r = _escenario(PASAPORTE + """
const marca = (q, p) => ({ ...q, por_ganar: p });
const e = libro([a.id], [{ pais: "yucatan", nombre: "Yucatán", cuenta: "1 de 3", sellos: [a, marca(falta, true), marca(lejos, false)] }]);
abrir();
const partes = raiz.querySelectorAll(".p-sellos");
const ids = (n) => n.querySelectorAll(".p-slot").map((s) => s.attrs["data-id"]);
const ganar = ids(partes[1]), todos = raiz.querySelectorAll(".p-todos").length, resto = ids(partes[2]);
const e2 = libro([a.id], [{ pais: "yucatan", nombre: "Yucatán", cuenta: "1 de 2", sellos: [a, marca(lejos, false)] }]);
VIAJE.pintar(raiz, e2, { estado: { nivel: "pasaporte" } });
console.log(JSON.stringify({ ganar, todos, resto, titulos: raiz.querySelectorAll("h3").length }));
""")
    assert r["ganar"] == ["yucatan/izamal/p"] and r["todos"] == 1 and r["resto"] == ["yucatan/campeche/p"]
    assert r["titulos"] == 1   # sin nada en camino no sale «por ganar»: solo «Mi pasaporte»


@con_node
def test_hoy_una_llegada_nueva_corre_hasta_la_meta_y_repetir_la_vuelve_a_correr():
    r = _tarjeta_hoy("""
guardado["viaje-hoy-7-progreso"] = "35";   // the old per-route key: seen on this phone before
const llegada = (id) => ({ ...viaje(35), estado: "llego", sentido: "ida", llegada: { id, ruta_id: "progreso", sentido: "ida" } });
const corre = (v) => { cuadros.length = 0; ojos.length = 0; const el = tarjeta(); VIAJE_HOY.pintar(el, v, 7); ve(1); return cuadros.length > 0; };
const sinLlegada = corre({ ...viaje(35), estado: "llego", sentido: "ida" });   // no `llegada`: quiet, as before
const primera = corre(llegada("p-progreso-ida-1"));   // not run under its own key: runs from the start
avanza(20000);
const guardadas = Object.keys(guardado).sort();
const otraVez = corre(llegada("p-progreso-ida-1"));   // already run: quiet
const repetida = corre(llegada("p-progreso-ida-2"));   // a repeat is a new arrival
const otraRuta = VIAJE_HOY.llegadaDe({ ...llegada("p-izamal-ida-1"), llegada: { id: "p-izamal-ida-1", ruta_id: "izamal", sentido: "ida" } });
console.log(JSON.stringify({ sinLlegada, primera, guardadas, otraVez, repetida, otraRuta }));
""")
    assert r["sinLlegada"] is False and r["primera"] is True and r["otraVez"] is False and r["repetida"] is True
    assert r["guardadas"] == ["viaje-hoy-7-progreso", "viaje-hoy-7-progreso-p-progreso-ida-1"] and r["otraRuta"] is None   # an arrival of another route does not mark this card


@con_node
def test_llegada_pendiente_una_ruta_repetida_vuelve_a_salir_y_la_primera_vez_conserva_sus_ids():
    r = _node("""
const q = (id, extra = {}) => sello(id, "a", { ruta: "a", escenas: { llegada: "llegada-x" }, idas: 1, regresos: 0, ...extra });
localStorage.setItem("viaje-sellos-7", JSON.stringify([]));
const uno = VIAJE.llegadaPendiente(pas(q("y/a/p")));
uno.anotar();
const guardado1 = guardado(), quieta = VIAJE.llegadaPendiente(pas(q("y/a/p")));
const otra = VIAJE.llegadaPendiente(pas(q("y/a/p", { idas: 2 })));   // the second time: a new arrival
otra.anotar();
console.log(JSON.stringify({ veces1: uno.veces, guardado1, quieta, veces2: otra.veces, guardado2: guardado(), llave: localStorage["viaje-escena-7-p-a-llegada-2"] }));
""")
    assert r["veces1"] == 1 and r["guardado1"] == ["y/a/p"] and r["quieta"] is None
    assert r["veces2"] == 2 and r["guardado2"] == ["y/a/p#2"] and r["llave"] == "1"


def _close_up(km: float, route_id: str = "santiago", todo: str = "") -> tuple:
    """The card of a route in progress that opens close up, painted; `todo` = what else to do before reading the «center» button."""
    pais = v.cargar("camino_primitivo")
    route = next(r for r in pais["rutas"] if r["id"] == route_id)
    vista = {"km": km, "pct": 10, "resumen": "r", "linea": "l", "mini": "m", "mapa_alt": "a", "personas": [], "otros": {"km": 0, "pct": 0},
             "cerca": dashboard_viaje.abre_cerca(pais["inicio"], route)}
    row = {**_ruta(route), "vista": vista, "en_curso": True, "hecha": False, "recomendada": False, "avance_km": 0}
    data = {"estado": "en_camino", "pais": {"id": "camino_primitivo", "nombre": "Camino"}, "paises": [], "mapa": _mapa(pais),
            "ruta": _ruta(route), "rutas": [row], "recomendada": route_id, "textos": {}}
    return _node(PANTALLA + f"const d = {json.dumps(data)};\n" + """
const map = () => raiz.querySelector(".v-mapa");
const read = () => { const b = el("v-center"); return b ? { label: b.attrs["aria-label"], svg: b.innerHTML.startsWith("<svg") } : null; };
""" + todo)


@con_node
def test_the_center_button_exists_only_in_the_close_view_and_says_where_it_goes():
    toggles = """
VIAJE.pintar(raiz, d, {});
const out = [read()];
// this DOM keeps what was appended when `innerHTML` is written, so the map is emptied before each repaint
const tap = (id) => { const button = el(id); map().hijos = []; button.toca("click"); };
tap("v-cerca");   // «see all» of the pill
out.push(read());
tap("v-cerca");
tap("v-zoom");    // the whole country
out.push(read());
tap("v-zoom");
VIAJE.pintarGrupo(raiz, d, {});
out.push(read());
console.log(JSON.stringify(out));
"""
    me, far, country, group = _close_up(40, todo=toggles)
    assert me == {"label": "center_me", "svg": True} and far is None and country is None
    assert group == {"label": "center_group", "svg": True}
    assert _close_up(0, todo=toggles)[0]["label"] == "center_start"
    assert _close_up(5, route_id="salas", todo="VIAJE.pintar(raiz, d, {});\nconsole.log(JSON.stringify([read()]));") == [None]


@con_node
def test_a_tap_on_the_center_button_puts_the_window_where_the_map_opens():
    out = _close_up(40, todo="""
VIAJE.pintar(raiz, d, {});
const opening = map().innerHTML.match(/viewBox="([^"]+)"/)[1];
const svg = new Nodo("svg");
map().append(svg);
el("v-center").toca("click");
console.log(JSON.stringify([opening, svg.attrs.viewBox]));
""")
    assert out[0] == out[1] and out[0] != "0 0 400 390"


# A gesture that starts on the zoomed map is the map's: no page scroll nor pull-to-refresh (holdGesture in viaje_mapa.js).
GESTURE = """
const heard = new Map();
const listen = Nodo.prototype.addEventListener;
Nodo.prototype.addEventListener = function (type, fn, options) {
  listen.call(this, type, fn);
  const of = heard.get(this) || heard.set(this, {}).get(this);
  (of[type] ||= []).push({ fn, options });
};
Object.assign(window, { scrollX: 0, scrollY: 0, scrollTo(x, y) { this.scrollY = y; } });
Object.defineProperty(globalThis, "navigator", { value: { userAgent: "Mozilla/5.0 (iPhone)" }, writable: true, configurable: true });
VIAJE.pintar(raiz, d, {});
const box = map();
let cancelled = 0;
const touch = (type, ...points) => (heard.get(box)[type] || []).forEach(({ fn }) => fn({ cancelable: true,
  touches: points.map(([clientX, clientY]) => ({ clientX, clientY })), preventDefault: () => { cancelled += 1; } }));
const move = (x, y) => { const before = cancelled; touch("touchmove", [x, y]); return cancelled > before; };
const down = () => touch("touchstart", [100, 100]);
const tap = (id) => { const button = el(id); box.hijos = []; button.toca("click"); };
"""


@con_node
def test_a_drag_that_starts_on_the_zoomed_map_cancels_the_touch_from_the_threshold_on():
    r = _close_up(40, todo=GESTURE + """
const zoomed = box.classList.contains("v-pan");
const options = heard.get(box).touchmove.map((l) => l.options);
down();
const moves = [move(102, 103), move(100, 130), move(100, 101), move(100, 70)];   // still a tap; drag; back over the start; reverse
touch("touchend");
down();
const tapAgain = move(101, 101);
touch("touchcancel");
tap("v-cerca");   // «see all»: the page scrolls as usual
const whole = box.classList.contains("v-pan");
down();
console.log(JSON.stringify({ zoomed, options, moves, tapAgain, whole, after: move(100, 200) }));
""")
    assert r["zoomed"] is True and r["options"] == [{"passive": False}]
    assert r["moves"] == [False, True, True, True] and r["tapAgain"] is False
    assert r["whole"] is False and r["after"] is False


@con_node
def test_in_the_android_app_the_page_leaves_the_top_while_the_finger_is_on_the_zoomed_map():
    r = _close_up(40, todo=GESTURE + """
const seen = [];
const cycle = (start = 0) => { window.scrollY = start; down(); const during = window.scrollY; touch("touchend"); seen.push([during, window.scrollY]); };
cycle();   // browser and iOS: the page is left alone
navigator.userAgent = "Mozilla/5.0 (Linux; Android 15) AhiLaLlevasApp/1.0 (android)";
cycle();
cycle(200);   // already scrolled: nothing to do
tap("v-cerca");
cycle();   // «see all»
console.log(JSON.stringify(seen));
""")
    assert r == [[0, 0], [1, 0], [200, 200], [0, 0]]


def test_touch_action_is_on_the_map_box_only_while_zoomed():
    css = (SITE / "viaje.css").read_text(encoding="utf-8")
    assert re.search(r"^\.v-mapa\.v-pan \{[^}]*touch-action: none;[^}]*overscroll-behavior: contain;", css, re.M)
    assert css.count("touch-action") == 1


@con_node
def test_the_1_px_of_the_map_gesture_does_not_close_the_small_menu_but_a_real_scroll_does():
    r = _pantalla("""
Nodo.prototype.getBoundingClientRect = () => ({ top: 0, bottom: 0, left: 0, width: 0, height: 0 });
Nodo.prototype.remove = () => {};
document.documentElement = { clientWidth: 360 };
Object.assign(window, { scrollY: 0, innerHeight: 700 });
let closed = 0;
DS.menuChico(new Nodo("button"), [{ texto: "a", alElegir() {} }], { alCerrar: () => { closed += 1; } });
const scroll = (y) => { window.scrollY = y; [...ventana.scroll].forEach((f) => f({ type: "scroll", target: document })); return closed; };
console.log(JSON.stringify([scroll(1), scroll(0), scroll(40)]));
""")
    assert r == [0, 0, 1]


@con_node
def test_hoy_no_bubble_while_a_celebration_card_is_up_and_the_thing_counts_as_seen():
    r = _tarjeta_hoy(SIN_MONITOS + """
globalThis.CELEBRA_HOY = { hayTarjeta: () => true };
guardado["viaje-hoy-7-g4-progreso"] = "23";
const el = tarjetaSin();
VIAJE_HOY.pintar(el, sinMonitos(23), 7); ve(1); avanza(20000);
console.log(JSON.stringify({ globos: globos(el).length, cosa: guardado["viaje-cosa-7-gorro"] }));
""")
    assert r == {"globos": 0, "cosa": "1"}   # no second notice, and it does not come back after the card is closed


@con_node
def test_hoy_once_arrived_no_faltan_of_an_intermediate_place():
    """I: an arrived card never says «Faltan N km para <lugar>», even if the place list has a stop past the total (stale or rescaled data)."""
    r = _tarjeta_hoy("""
guardado["viaje-hoy-7-progreso"] = "20";
const el = tarjeta(), dice = () => el.partes[".vr-falta"].textContent;
const v = { ...viaje(35), estado: "llego", lugares: [...viaje(35).lugares, { nombre: "Hoctún", km: 36.7, dibujo: "pueblo" }] };
VIAJE_HOY.pintar(el, v, 7);
ve(1); avanza(12000, dice);
console.log(JSON.stringify({ vistos: [...vistos], fin: dice() }));
""")
    assert not any("Hoctún" in x for x in r["vistos"]) and "Hoctún" not in r["fin"]


@con_node
def test_the_scene_that_opens_when_the_trip_starts_says_the_trip_started():
    """Simulation 3: after «Empezar este viaje» the big scene opened and nothing said the trip had started. Only the self-opened start
    (`auto`) says it in its title and in its closing card; a repeat by hand keeps «¡Arrancas!»."""
    r = _reproductor("""
const fin = () => dialogo().querySelector("h4").textContent;
ESCENAS.abrir(ruta({ llegada: null, hasta: "salida", destino: "Izamal", auto: true }));
avanza(4500); const sola = [letrero(), titulo()];
avanza(9000); sola.push(fin());
dialogo().toca("close");
ESCENAS.abrir(ruta({ llegada: null, hasta: "salida", destino: "Izamal", grupo: true, auto: true, salida: o({ grupo: true }) }));
avanza(4500); const grupo = letrero();
dialogo().toca("close");
ESCENAS.abrir(ruta({ llegada: null, hasta: "salida", destino: "Izamal" }));
avanza(4500); const mano = letrero();
console.log(JSON.stringify({ sola, grupo, mano }));
""")
    assert r["sola"][0].endswith("esc_empezo") and r["sola"][1] == "esc_salida_t" and r["sola"][2] == "esc_empezo"
    assert r["grupo"].endswith("esc_empezo_g") and r["mano"].endswith("esc_salida")


@con_node
def test_las_rutas_con_nivel_lo_dicen_y_una_cerrada_sale_apagada_sin_boton_y_sin_cambiar_la_estructura():
    r = _pantalla("""
T = (k, v) => k.replace("sitio.viaje.", "") + (v ? JSON.stringify(v) : "");
d.rutas[2].locked = true;
d.rutas.forEach((x, i) => { x.nivel = i + 1; });
VIAJE.pintar(raiz, d, { csrf: "c" });
const chips = () => raiz.querySelectorAll(".v-ruta");
const antes = foto();
const cerrada = chips()[2];
const clases = chips().map((c) => c.attrs.class);
const textos = chips().slice(0, 3).map((c) => c.querySelector("small").textContent);
cerrada.toca("click");
const tapada = el("v-accion").disabled;
chips()[0].toca("click");
console.log(JSON.stringify({ antes, despues: foto(), clases, textos, tapada, libre: !!el("v-accion").disabled }));
""", estado="sin_empezar", ruta=None)
    assert r["antes"] == r["despues"]   # looking at a closed level never changes the structure
    assert r["clases"][2] == "v-ruta bloqueada" and r["clases"][0] == "v-ruta"
    assert r["textos"][1] == 'nivel_km{"n":2,"km":40}' and r["tapada"] is True and r["libre"] is False


def test_sim6_b2_map_stop_labels_use_the_readers_unit():
    """Sim6 B2 #8: «Dzibilchaltún · 15» was a bare km number for a miles reader; the label converts and names the unit."""
    fuente = (SITE / "viaje_mapa.js").read_text(encoding="utf-8")
    assert "` · ${k}`" not in fuente and "U.dist(k, 1)" in fuente and "U.label()" in fuente


def test_version_selector_has_a_fixed_note_under_it():
    from pathlib import Path
    site = Path(__file__).resolve().parent.parent / "site"
    assert 'T("sitio.viaje.version_nota")' in (site / "viaje.js").read_text(encoding="utf-8")
    assert ".v-version-nota" in (site / "viaje.css").read_text(encoding="utf-8")


def test_map_hides_a_name_that_would_overlap_another_instead_of_drawing_it_on_top():
    from pathlib import Path
    mapa = (Path(__file__).resolve().parent.parent / "site" / "viaje_mapa.js").read_text(encoding="utf-8")
    assert "if (spot && !big && idx !== 0 && clashes(" in mapa


def test_sim6_b4_the_personal_passport_never_plays_the_pending_departure_scene_over_itself():
    """Sim6 B4 (item 11): «Ver pasaporte» from a festejo opened the personal trip with its «Salida» scene covering the passport."""
    fuente = (SITE / "viaje.js").read_text(encoding="utf-8")
    personal = fuente.split("function pintar(")[1].split("function pantallaLlego")[0]
    assert "if (!pasaporte) esperarSola(raiz, sola, tarjeta);" in personal   # the scene waits for the map; the passport is what was asked for


@con_node
def test_group_change_mode_the_current_route_cannot_be_chosen_again():
    r = _pantalla("""
d.cambio = true; d.puede_elegir = true;
VIAJE.pintarGrupo(raiz, d, { url: "/api/grupos/3/viaje/elegir", csrf: "c" });
const out = {};
d.rutas.forEach((x) => {
  el("v-fila-" + x.id).toca("click");
  out[x.id] = [el("v-accion").textContent, !!el("v-accion").disabled];
});
console.log(JSON.stringify({ out, actual: d.ruta.id }));
""", estado="sin_empezar")
    for ruta_id, (texto, quieta) in r["out"].items():
        assert (texto, quieta) == (("g_van_en_esta", True) if ruta_id == r["actual"] else ("cambiar_a_esta", False)), ruta_id


@con_node
def test_the_group_list_is_a_ranking_without_percent_and_the_change_confirm_says_the_km_carried():
    """Sim6 F1: most km first, «Tú» marked, the gray bucket last, no «%»; in the change window the confirm says what they keep."""
    gente = [{"nombre": "Ana", "color": 1, "km": 3, "pct": 9, "yo": True, "foto": None, "puesto": 2},
             {"nombre": "Beto", "color": 2, "km": 9, "pct": 25, "yo": False, "foto": None, "puesto": 1}]
    vista = {"km": 14, "pct": 40, "resumen": "r", "linea": "l", "mini": "m", "mapa_alt": "a", "personas": gente, "otros": {"km": 2, "pct": 6}}
    r = _pantalla("""
T = (k, v) => k.replace("sitio.viaje.", "") + (v ? JSON.stringify(v) : "");
const txt = (n) => (n.texto !== undefined ? n.texto : (n.hijos || []).map(txt).join(" "));
VIAJE.pintarGrupo(raiz, { ...d, estado: "sin_ruta", ruta: null, cambio: true, n_personas: 3, puede_elegir: true,
  rutas: d.rutas.map((x) => ({ ...x, vista: VISTA, llevaria: x.id === "progreso" ? { km: 22.5, guardados: 0, total: 35, casi: false, texto: "t", detalle: "d" } : null })) },
  { url: "/api/grupos/3/viaje/elegir", csrf: "c" });
const filas = raiz.querySelectorAll("li").map(txt);
el("v-fila-progreso").toca("click");
el("v-accion").toca("click");
console.log(JSON.stringify({ filas, confirma: txt(document.body.hijos.at(-1)) }));
""".replace("VISTA", json.dumps(vista)))
    km = [f for f in r["filas"] if "g_km_de" in f][:3]
    assert len(km) == 3 and "Beto" in km[0] and "Tú" not in km[0] and "g_tu" in km[1] and "g_otros" in km[2]   # the stub T keeps the key
    assert not any("pct" in f or "%" in f for f in km)
    assert 'g_elegir_lleva{"km":"22.5"}' in r["confirma"]


@con_node
def test_the_group_list_paints_every_row_with_six_and_with_seven_rows():
    """Sim6 F1 (E1): the dump of a phone showed 5 of 6 rows (only what was on screen); the list itself never drops or caps a row."""
    for n, otros_km in ((6, 0), (6, 2), (9, 2)):
        gente = [{"nombre": f"P{i}", "color": i % 12 + 1, "km": 20 - i, "pct": 1, "yo": i == 2, "foto": None, "puesto": i + 1} for i in range(n)]
        vista = {"km": 50, "pct": 40, "resumen": "r", "linea": "l", "mini": "m", "mapa_alt": "a", "personas": gente, "otros": {"km": otros_km, "pct": 0}}
        r = _pantalla("""
VIAJE.pintarGrupo(raiz, { ...d, rutas: d.rutas.map((x) => ({ ...x, vista: VISTA })) }, {});
console.log(JSON.stringify({ filas: raiz.querySelectorAll("li").length }));
""".replace("VISTA", json.dumps(vista)))
        assert r["filas"] >= n + (1 if otros_km else 0)


@con_node
def test_in_the_change_window_the_buttons_of_a_done_route_say_they_change_the_route():
    """Sim6 F1 (E2): a done route offers «Hacer la ida / el regreso» (the server allows choosing it); in the window they say «Cambiar: …»."""
    def botones(cambio):
        return _pantalla("""
const rutas = d.rutas.map((x) => ({ ...x, puede_regreso: true }));
VIAJE.pintarGrupo(raiz, { ...d, estado: "sin_ruta", ruta: null, cambio: CAMBIO, puede_elegir: true, rutas }, { url: "/api/grupos/3/viaje/elegir", csrf: "c" });
console.log(JSON.stringify([el("v-hacer-ida").textContent, el("v-hacer-regreso").textContent]));
""".replace("CAMBIO", cambio))
    assert [t.split("{")[0] for t in botones("false")] == ["hacer_ida", "hacer_regreso"]
    assert [t.split("{")[0] for t in botones("true")] == ["cambiar_hacer_ida", "cambiar_hacer_regreso"]
