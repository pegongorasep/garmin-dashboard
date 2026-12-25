"""Bailes B3: the nine dances of site/bailes.js (node): no NaN in any frame and every point inside the card of the approved sample."""
import json
import subprocess

from test_sitio_arte import DOM, SITE, con_node

ZONAS = ["yucatan", "holanda", "camino_primitivo", "baja_california"]
# The sample draws each dance in `viewBox="-50 -100 100 116"`; the head (radius 15 + halo) must fit there too.
CAJA = {"x0": -50, "x1": 50, "y0": -100, "y1": 16}


def _node(js):
    fuente = "".join((SITE / f).read_text(encoding="utf-8") for f in ("vestuario.js", "corredor.js", "bailes.js"))
    pre = """Nodo.prototype.appendChild = function (x) { x.padre = this; this.hijos.push(x); return x; };
Object.defineProperty(Nodo.prototype, "parentNode", { get() { return this.padre; } });
Object.defineProperty(Nodo.prototype, "nextSibling", { get() { return this.padre ? this.padre.hijos[this.padre.hijos.indexOf(this) + 1] || null : null; } });
Nodo.prototype.insertBefore = function (x, ref) { if (x.padre) x.padre.hijos.splice(x.padre.hijos.indexOf(x), 1); x.padre = this; this.hijos.splice(ref ? this.hijos.indexOf(ref) : this.hijos.length, 0, x); return x; };
Nodo.prototype.remove = function () { if (this.padre) this.padre.hijos.splice(this.padre.hijos.indexOf(this), 1); this.padre = null; };
"""
    r = subprocess.run(["node", "-"], input=DOM + pre + fuente + js, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


def _recorre():
    return _node("""
const out = { malos: [], cuadros: 0, dur: {}, minmax: [1e9, 1e9, -1e9, -1e9] };
const M = BAILES.MM, caja = %s;
for (const z of %s) for (const n of [1, 2, 3]) {
  const dur = BAILES[z].dur[n - 1]; out.dur[z + n] = dur;
  for (let t = 0; t <= dur + 1e-9; t += 0.02) {
    const r = BAILES[z].f(t, n), k = r.k || 1, sx = r.sx === undefined ? 1 : r.sx, x = r.x || 0, off = r.off || 0, H = r.H;
    const pts = [H.cadera, H.hombro, [H.hombro[0] + M.cuello, M.cy]];
    H.lados.forEach((l) => pts.push(l.rodilla, l.pie, l.codo, l.mano));
    out.cuadros++;
    if (![r.x || 0, off, k, sx, r.fase || 0, ...pts.flat()].every(Number.isFinite)) { out.malos.push(`${z}${n} t=${t.toFixed(2)} NaN`); continue; }
    pts.forEach((p, i) => {
      const rad = i === 2 ? M.r : 0, px = x + k * sx * p[0], py = off + k * p[1];
      out.minmax = [Math.min(out.minmax[0], px - rad), Math.min(out.minmax[1], py - rad), Math.max(out.minmax[2], px + rad), Math.max(out.minmax[3], py)];
      if (px - rad < caja.x0 || px + rad > caja.x1 || py - rad < caja.y0 || py > caja.y1) out.malos.push(`${z}${n} t=${t.toFixed(2)} point ${i} at ${px.toFixed(1)},${py.toFixed(1)}`);
    });
  }
}
console.log(JSON.stringify(out));
""" % (json.dumps(CAJA), json.dumps(ZONAS)))


@con_node
def test_cada_baile_nivel_y_cuadro_sin_nan_y_dentro_de_la_caja():
    r = _recorre()
    assert r["malos"] == [], r["malos"][:10]
    assert r["cuadros"] > 9 * 100
    print("observed bounds [x0 y0 x1 y1]:", r["minmax"])


@con_node
def test_los_bailes_no_tocan_el_catalogo_y_solo_la_jarana_3_lleva_charola():
    r = _node("""
console.log(JSON.stringify({ props: %s.map((z) => BAILES[z].props), cosa: VESTUARIO.ranuraDe("baile_charola") }));
""" % json.dumps(ZONAS))
    assert r["props"] == [[[], [], ["baile_charola"]], [[], [], []], [[], [], []], [[], [], []]]
    assert r["cosa"] == "cabeza"


@con_node
def test_animar_pone_la_charola_solo_durante_la_jarana_3_y_restaura():
    r = _node("""
let raf = []; globalThis.requestAnimationFrame = (f) => { raf.push(f); return raf.length; }; globalThis.cancelAnimationFrame = () => {};
let ahoraMs = 0; globalThis.performance = { now: () => ahoraMs };
const piezas = (n) => (n.attrs && n.attrs["data-pieza"] ? [n.attrs["data-pieza"]] : []).concat(...(n.hijos || []).map(piezas));
const svg = new Nodo("svg"), m = CORREDOR.monito(svg, { viste: ["sombrero", "botas"] });
const antes = piezas(svg).filter((x, i, a) => a.indexOf(x) === i).sort();
let terminado = 0, durante = null;
BAILES.animar(m, svg, "yucatan", 3, { alTerminar: () => { terminado++; } });
durante = piezas(svg).filter((x, i, a) => a.indexOf(x) === i).sort();
const oculto = m.g.attrs.display;
ahoraMs = 1000; raf.shift()();
ahoraMs = 8000; raf.shift()();
const despues = piezas(svg).filter((x, i, a) => a.indexOf(x) === i).sort();
let quietoTerminado = 0;
const m2 = CORREDOR.monito(svg, { viste: [] });
BAILES.animar(m2, svg, "holanda", 1, { alTerminar: () => { quietoTerminado++; } })();   // cancelled at once: alTerminar never comes
console.log(JSON.stringify({ antes, durante, oculto, despues, terminado, quietoTerminado }));
""")
    assert r["antes"] == ["botas", "sombrero"]
    assert "baile_charola" in r["durante"]
    assert r["oculto"] == "none" and r["terminado"] == 1 and r["quietoTerminado"] == 0
    assert "baile_charola" not in r["despues"] and r["despues"] == ["botas", "sombrero"]


@con_node
def test_en_la_figura_alta_el_cuerpo_baila_a_su_tamano_y_la_cabeza_no_flota():
    """Mi monito draws the tall «figura»: the dance is rebuilt on its bones, so the shoulders stay just under its head (cy -68) in every frame."""
    r = _node("""
const F = CORREDOR.datos.CUERPOS.figura.M, out = [];
for (const z of %s) for (const n of [1, 2, 3]) for (let t = 0; t <= BAILES[z].dur[n - 1]; t += 0.05) {
  const H = BAILES.aCuerpo(BAILES[z].f(t, n), F).H, gap = H.hombro[1] - (F.cy + F.r);
  if (!(gap > -2 && gap < 8)) out.push(`${z}${n} t=${t.toFixed(2)} gap ${gap.toFixed(1)}`);
}
console.log(JSON.stringify(out));
""" % json.dumps(ZONAS))
    assert r == [], r[:10]
