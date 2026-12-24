"""Cabezones CB2b: distancia entre corredores según cuántos son, quién va encima, cuántas cabecitas caben en Hoy y cuántos monitos en la fila (node)."""
import json
import re
import subprocess

from test_sitio_arte import DOM, SITE, con_node


def _node(js, *archivos):
    fuente = "".join((SITE / f).read_text(encoding="utf-8") for f in ("base.js", *archivos))
    # de vista_grupo.js solo las dos funciones puras (el resto pide el DOM completo de la página)
    pre = "Nodo.prototype.appendChild = function (x) { if (x.padre) x.padre.hijos = x.padre.hijos.filter((h) => h !== x); x.padre = this; this.hijos.push(x); return x; };\nglobalThis.fmt = (n) => String(n);\n"
    r = subprocess.run(["node", "-"], input=DOM + pre + fuente + js, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


def _puras_grupo():
    s = (SITE / "vista_grupo.js").read_text(encoding="utf-8")
    a, b = s.index("const MONITO_MIN"), s.index("function tarjetaMonitosGrupo")
    return s[a:b]


@con_node
def test_sepde_y_caja_usan_la_misma_distancia_por_defecto():
    r = _node("""
const c = (n) => CORREDOR.caja(n, 0, 1), x = (n) => { const q = c(n); return q.x1 - q.x0; };
console.log(JSON.stringify({ s: [1, 3, 4, 6].map(CORREDOR.sepDe), anchos: [1, 3, 4, 6].map(x), con: CORREDOR.caja(3, 0, 1, 10).x1 }));
""", "corredor.js")
    assert r["s"] == [33, 33, 22, 22]
    assert r["anchos"] == [44, 44 + 66, 44 + 66, 44 + 110]   # (n-1) * sep + 2 * MEDIO; 4 corredores: 3 * 22 = 66
    assert r["con"] == 10 + 22


@con_node
def test_quien_tiene_yo_se_pinta_encima_sin_cambiar_de_lugar():
    r = _node("""
const svg = new Nodo("svg");
const p = CORREDOR.peloton(svg, [{ color: "a" }, { color: "b", yo: true }, { color: "c" }, { color: "d" }], 0);
p.coloca(100, 50, 1, 1);
const g = svg.hijos[0], orden = g.hijos.map((n) => /translate\\(([-\\d.]+)/.exec(n.attrs.transform)[1]);
console.log(JSON.stringify({ orden, n: g.hijos.length }));
""", "corredor.js")
    # lugares: 100 + (i - 1.5) * 22 = 78.5, 100.5, 122.5, 144.5: el del lugar 1 queda al final de los nodos
    assert r["n"] == 4 and r["orden"] == ["67", "111", "133", "89"]


@con_node
def test_hoy_cuantas_cabecitas_caben():
    r = _node("""
const a = (n, W) => VIAJE_HOY.caben(n, W);
const lista = [0, 1, 2, 3, 4, 5, 6, 7].map((i) => ({ id: i, turno: [3, 0, 7, 1, 6, 2, 5, 4][i] }));
console.log(JSON.stringify({ chico: a(12, 200), tres: a(3, 200), uno: a(1, 200), ancho: a(12, 400), todos: a(12, 3000),
  elegidas: VIAJE_HOY.elegir(lista, 4).map((q) => q.id), sin: VIAJE_HOY.elegir([{ id: "a" }, { id: "b" }, { id: "c" }], 2).map((q) => q.id) }));
""", "viaje_hoy.js")
    assert r["chico"] == 3 and r["tres"] == 3 and r["uno"] == 1   # a lo más 3, menos solo si son menos
    assert r["ancho"] == 3 and r["todos"] == 3
    assert r["elegidas"] == [0, 1, 3, 5]   # turnos 3, 0, 1, 2: los cuatro menores en el orden de la lista
    assert r["sin"] == ["a", "b"]


@con_node
def test_monitos_caben_en_la_fila():
    r = _node(_puras_grupo() + """
const lista = [{ turno: 2 }, { turno: 0 }, { turno: 1 }, { turno: 3 }];
console.log(JSON.stringify({ caben: [[12, 340, 8], [12, 1000, 8], [3, 1000, 8], [12, 10, 8], [12, 46, 8], [12, 100, 8]].map((a) => monitosCaben(...a)),
  elegidos: monitosElegidos(lista, 2), todos: monitosElegidos(lista, 9) }));
""")
    assert r["caben"] == [6, 12, 3, 1, 1, 2]
    assert r["elegidos"] == [1, 2] and r["todos"] == [0, 1, 2, 3]


def test_el_codigo_no_pierde_nada():
    assert re.search(r"\.gm-uno\[hidden\]\s*\{\s*display:\s*none", (SITE / "styles.css").read_text(encoding="utf-8"))


@con_node
def test_carita_solo_sin_foto_y_si_se_lee():
    r = _node("""
const cuenta = (quien) => {
  const svg = new Nodo("svg");
  const m = CORREDOR.monito(svg, quien);
  const todos = [];
  const baja = (n) => { todos.push(n); (n.hijos || []).forEach(baja); };
  baja(m.g);
  return { ojos: todos.filter((n) => n.attrs.class === "v-ojo").length, bocas: todos.filter((n) => n.attrs.class === "v-sonrisa").length };
};
console.log(JSON.stringify({
  sin: cuenta({}), foto: cuenta({ foto: "x.jpg" }), grande: cuenta({ alto: 75 }), limite: cuenta({ alto: 29 }),
  chico: cuenta({ alto: 28 }), mini: cuenta({ nivel: "mini" }),
}));
""", "corredor.js")
    assert r["sin"] == {"ojos": 2, "bocas": 1}
    assert r["foto"] == {"ojos": 0, "bocas": 0}
    assert r["grande"] == {"ojos": 2, "bocas": 1}
    assert r["limite"] == {"ojos": 2, "bocas": 1}   # eye radius 0.105 * 15 * 29 / 75 = 0.61 px
    assert r["chico"] == {"ojos": 0, "bocas": 0}    # 0.59 px: below the threshold
    assert r["mini"] == {"ojos": 0, "bocas": 0}     # forced mini without a known height cannot be checked


@con_node
def test_figura_grande_sin_alto_lleva_carita():
    """The big «Mi monito» is drawn through the viewBox with no `alto`: it has a face; forced mini and a photo do not."""
    r = _node("""
const cuenta = (hace, quien) => {
  const svg = new Nodo("svg");
  const m = hace(svg, quien);
  const todos = [];
  const baja = (n) => { todos.push(n); (n.hijos || []).forEach(baja); };
  baja(m.g);
  return { ojos: todos.filter((n) => n.attrs.class === "v-ojo").length, bocas: todos.filter((n) => n.attrs.class === "v-sonrisa").length };
};
console.log(JSON.stringify({
  sin: cuenta(CORREDOR.figura, {}), mini: cuenta(CORREDOR.figura, { nivel: "mini" }), foto: cuenta(CORREDOR.figura, { foto: "x.jpg" }),
  chica: cuenta(CORREDOR.figura, { alto: 20 }),
}));
""", "corredor.js")
    assert r["sin"] == {"ojos": 2, "bocas": 1}
    assert r["mini"] == {"ojos": 0, "bocas": 0}
    assert r["foto"] == {"ojos": 0, "bocas": 0}
    assert r["chica"] == {"ojos": 0, "bocas": 0}   # with a known height the pixel threshold still applies
