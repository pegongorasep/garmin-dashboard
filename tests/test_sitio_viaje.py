"""Tu viaje en el teléfono: qué sellos son nuevos y cuándo sale la celebración (una por teléfono y cuenta), y que con una ruta en curso
solo se vea esa, con «Abandonar ruta» en el ⋯, y cómo se ve el viaje sin ruta (node, DOM mínimo)."""
import json
import re
import subprocess

from test_sitio_arte import DOM, SITE, con_node

import viaje as v
from web.sitio import ESTATICOS_SITE
from web.viaje import _mapa, _ruta

TELEFONO = """
class Almacen { getItem(k) { if (globalThis.falla) throw new Error("no"); return k in this ? this[k] : null; } setItem(k, v) { this[k] = String(v); } }
globalThis.localStorage = new Almacen();
globalThis.falla = false;
let llave = 7;
const ui = () => ({ primer_inicio: llave === null ? {} : { barras: { llave } } });
const tarjetas = [];
globalThis.CELEBRA = { escena: (t, d) => ({ t, d }), tarjeta: (o) => { tarjetas.push(o); return { nodo: { id: tarjetas.length }, abrir() {} }; } };
T = (k, v) => k.replace("sitio.viaje.", "") + (v ? JSON.stringify(v) : "");
const sello = (id, nombre, extra = {}) => ({ id, nombre, dibujo: "faro", hecho: true, fecha: "25 nov 2026", grupo: false, grupo_nombre: "", reciente: false, ...extra });
const pas = (...s) => ({ hojas: [{ pais: "yucatan", sellos: s }], orden: s.map((x) => x.id) });
const caja = { querySelector: () => ({ prepend() {} }) };
const guardado = () => (localStorage.getItem("viaje-sellos-7") === null ? null : JSON.parse(localStorage.getItem("viaje-sellos-7")));
"""


def _node(js):
    fuente = "".join((SITE / f).read_text(encoding="utf-8") for f in ("base.js", "iconos.js", "componentes.js", "viaje.js"))
    # por la entrada estándar: como argumento, en Linux no cabe más de 128 KB
    r = subprocess.run(["node", "-"], input=DOM + fuente + TELEFONO + js, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


@con_node
def test_nuevos_primera_vez_solo_los_de_hoy_y_con_registro_los_que_faltan():
    r = _node("""
const s = { a: sello("a", "A"), b: sello("b", "B", { reciente: true }), c: sello("c", "C") };
console.log(JSON.stringify([VIAJE.nuevos(["a", "b", "c"], s, null), VIAJE.nuevos(["a", "b", "c"], s, ["a"]), VIAJE.nuevos(["a", "b", "c"], s, ["a", "b", "c"]),
  VIAJE.nuevos(["a", "x"], s, [])]));
""")
    assert r == [["b"], ["b", "c"], [], ["a"]]


@con_node
def test_celebra_una_sola_vez_nombra_el_ultimo_y_anota():
    r = _node("""
const p = pas(sello("y/a/p", "Progreso"), sello("y/b/p", "Izamal", { grupo: true, grupo_nombre: "Los del domingo" }));
localStorage.setItem("viaje-sellos-7", JSON.stringify([]));   // un teléfono que ya conoce la cuenta
VIAJE.celebrar(caja, p);
const t = tarjetas[0];
const antes = guardado();   // aún no se anota: sale al terminar la animación
t.onFin();
VIAJE.celebrar(caja, p);   // repintar: no vuelve a salir
console.log(JSON.stringify({ n: tarjetas.length, titulo: t.titulo, lineas: t.lineas, escena: t.escena, antes, despues: guardado() }));
""")
    assert r["n"] == 1 and r["titulo"] == 'cel_t{"ruta":"Izamal"}'   # varios nuevos: una sola, la del último
    assert r["lineas"] == ["cel_l1", 'cel_l2{"grupo":"Los del domingo"}', "25 nov 2026"] and r["escena"]["t"] == "sello"
    assert r["antes"] == [] and r["despues"] == ["y/a/p", "y/b/p"]


@con_node
def test_telefono_nuevo_no_celebra_sellos_viejos_y_los_anota():
    r = _node("""
VIAJE.celebrar(caja, pas(sello("y/a/p", "Progreso")));
const sinCeleb = tarjetas.length, anotado = guardado();
globalThis.falla = true;
VIAJE.celebrar(caja, pas(sello("y/a/p", "Progreso"), sello("y/z/p", "Z", { reciente: true })));   // el teléfono no deja leer: nada
globalThis.falla = false;
llave = null;
VIAJE.celebrar(caja, pas(sello("y/z/p", "Z", { reciente: true })));   // sin llave de cuenta: nada
llave = 7;
localStorage.setItem("viaje-sellos-7", "{roto");
VIAJE.celebrar(caja, pas(sello("y/z/p", "Z", { reciente: true })));   // registro roto = primera vez: celebra el de hoy
console.log(JSON.stringify({ sinCeleb, anotado, n: tarjetas.length, titulo: tarjetas[0] && tarjetas[0].titulo }));
""")
    assert r["sinCeleb"] == 0 and r["anotado"] == ["y/a/p"] and r["n"] == 1 and r["titulo"] == 'cel_t{"ruta":"Z"}'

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
    solo = {"rutas": 0, "accion": False, "zoom": False, "mas": True, "paneles": 1, "titulo": 0}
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
    assert not r["miembro"]["mas"] and r["miembro"]["rutas"] == 0 and not r["miembro"]["accion"] and not r["miembro"]["zoom"]
    assert r["miembroSin"]["rutas"] > 1 and not r["miembroSin"]["accion"] and not r["miembroSin"]["mas"]
    assert r["admin"]["mas"] and r["admin"]["rutas"] == 0 and r["sin"]["rutas"] > 1 and r["sin"]["accion"] and not r["sin"]["mas"]
    assert r["avisos"] == 1 and r["posts"] == [["/api/grupos/3/viaje/abandonar", {"csrf": "c", "ruta": "izamal"}]]


@con_node
def test_sin_empezar_la_fila_con_boton_y_sin_menu():
    r = _pantalla("""
VIAJE.pintar(raiz, d, {});
console.log(JSON.stringify([foto(), el("v-accion").textContent]));
""", estado="sin_empezar", ruta=None)
    assert r[0]["rutas"] > 1 and r[0]["accion"] and r[0]["zoom"] and not r[0]["mas"] and r[1] == "empezar"


@con_node
def test_el_corredor_corre_solo_desde_atras_de_lo_ultimo_visto():
    r = _node("""
console.log(JSON.stringify([[12, 100], [null, 100], [undefined, 100], [100, 100], [120, 5], [-3, 10], [99.99, 100], [0, 8]].map(([g, k]) => VIAJE.desdeDe(g, k))));
""")
    assert r == [12, 100, 100, 100, 5, 10, 100, 0]


def test_el_corredor_se_pide_solo_al_abrir_tu_viaje_y_sin_colores_sueltos():
    indice = (SITE / "index.html").read_text(encoding="utf-8")
    assert 'id="dif-corredor-js" href="corredor.js"' in indice and '<script src="corredor.js"' not in indice
    assert "corredor.js" in ESTATICOS_SITE
    for nombre in ("corredor.js", "viaje.js"):
        assert not re.search(r"#[0-9a-fA-F]{6}\b|\brgba?\(", (SITE / nombre).read_text(encoding="utf-8")), nombre
