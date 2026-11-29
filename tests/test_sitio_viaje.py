"""Tu viaje V3 (teléfono): qué sellos son nuevos y cuándo sale la celebración, una por teléfono y cuenta (node, DOM mínimo)."""
import json
import subprocess

from test_sitio_arte import DOM, SITE, con_node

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
    r = subprocess.run(["node", "-e", DOM + fuente + TELEFONO + js], capture_output=True, text=True)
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
