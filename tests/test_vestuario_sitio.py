"""Vestuario V2: los dibujos de site/vestuario.js (uno por cosa de los yaml y ninguno de sobra), las regiones del cuerpo y los niveles de detalle (node)."""
import json
import re
import subprocess

import pytest

import viaje
from viaje import orden
from test_sitio_arte import DOM, SITE, con_node

RAIZ = SITE.parent
ZONAS_CON_VESTUARIO = (*viaje.PAISES, *orden.TRIPS)   # the ordered trips (Baja California) have their own wardrobe


def _node(js, *archivos):
    fuente = "".join((SITE / f).read_text(encoding="utf-8") for f in archivos)
    pre = "Nodo.prototype.appendChild = function (x) { x.padre = this; this.hijos.push(x); return x; };\n"
    r = subprocess.run(["node", "-"], input=DOM + pre + fuente + js, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


@con_node
def test_cada_cosa_de_los_yaml_tiene_dibujo_y_no_sobra_ninguno():
    dibujadas = set(_node("console.log(JSON.stringify(Object.keys(VESTUARIO.COSAS)));", "vestuario.js"))
    catalogo = {c for z in ZONAS_CON_VESTUARIO for c in viaje.vestuario(z)["cosas"]}
    assert catalogo - dibujadas == set(), "cosas sin dibujo en site/vestuario.js"
    assert dibujadas - catalogo == set(), "dibujos sin cosa en viaje/vestuario/*.yaml"


@con_node
def test_cada_dibujo_sigue_a_su_ranura_y_su_base():
    r = _node("console.log(JSON.stringify(Object.entries(VESTUARIO.COSAS).map(([id, c]) => [id, c.r || null, c.sobre || null, VESTUARIO.ranuraDe(id)])));", "vestuario.js")
    for z in ZONAS_CON_VESTUARIO:
        for cosa, x in viaje.vestuario(z)["cosas"].items():
            _, ranura, sobre, final = next(f for f in r if f[0] == cosa)
            assert (ranura, sobre) == (x["ranura"], x["sobre"]), cosa
            assert final in viaje.RANURAS, cosa


@con_node
def test_las_cosas_caben_en_su_region_y_las_regiones_no_se_enciman():
    r = subprocess.run(["node", str(RAIZ / "tests" / "vestuario_regiones.js"), str(SITE / "vestuario.js"), str(SITE / "corredor.js")], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-1500:]
    m = json.loads(r.stdout)
    assert m["fuera"] == {"monito": [], "figura": []}, m["fuera"]   # ninguna cosa fuera de la región de su ranura (el marco no cambia con la pose)
    assert m["encimadas"] == {"monito": [], "figura": []}, m["encimadas"]   # torso, hombros, mano y muñeca no cuentan
    assert m["grandes"] == [], m["grandes"]   # el monito no crece: cada cosa cabe en su caja
    v = m["visible"]   # cuello y pecho no los tapa la cabeza (caja entera de la cosa, 12 poses); el cuello queda pegado a la barbilla
    assert v["min"]["figura"] >= 70, v["peor"]
    assert v["min"]["monito"] >= 60, v["peor"]   # el monito no cambia: sus bufandas ya medían 63 % (la caja incluye esquinas vacías)
    assert v["lejos"] == [], v["lejos"]
    assert len(m["poses"]) == 15   # monito (normal y mini) y figura, en las 5 poses, con todo puesto y las regiones


@con_node
@pytest.mark.parametrize("archivo", ["vestuario.js", "corredor.js", "vista_progreso.js", "vista_grupo.js", "vista_chat.js", "vista_feed.js"])
def test_node_check(archivo):
    r = subprocess.run(["node", "--check", str(SITE / archivo)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-800:]


@con_node
def test_viste_y_los_niveles_de_detalle():
    r = _node("""
const ids = (n, s = new Set()) => { if (n.attrs && n.attrs["data-pieza"]) s.add(n.attrs["data-pieza"]); (n.hijos || []).forEach((x) => ids(x, s)); return s; };
const pinta = (cuerpo, q) => [...ids((() => { const svg = new Nodo("svg"); CORREDOR[cuerpo](svg, q); return svg; })())].sort();
const baston = ["baston", "botas", "sombrero", "capa"];
console.log(JSON.stringify({
  viste: pinta("monito", { viste: baston }), nada: pinta("monito", {}), viejo: pinta("monito", { piezas: baston }),   // `piezas` ya no vale
  mini: pinta("monito", { viste: baston, nivel: "mini" }), chico: pinta("monito", { viste: baston, alto: 40 }), grande: pinta("monito", { viste: baston, alto: 90 }),
  figura: pinta("figura", { viste: baston }), raro: pinta("monito", { viste: ["no_existe", "sombrero"] }),
  nivel: [CORREDOR.nivelDe(59), CORREDOR.nivelDe(60), CORREDOR.nivelDe(0)], px: CORREDOR.MINI_PX,
}));
""", "base.js", "vestuario.js", "corredor.js")
    assert r["viste"] == r["figura"] == r["grande"] == sorted(["baston", "botas", "sombrero", "capa"])
    assert r["nada"] == r["viejo"] == []
    assert r["mini"] == r["chico"] == ["capa", "sombrero"]   # mini: solo cabeza, espalda, hombros y torso
    assert r["raro"] == ["sombrero"]
    assert r["nivel"] == ["mini", "normal", "normal"] and r["px"] == 60


@con_node
def test_sin_vestuario_js_el_monito_sale_sin_cosas():
    r = _node("""
const svg = new Nodo("svg"); const m = CORREDOR.monito(svg, { viste: ["sombrero"], reloj: true }); m.pose("corre", 1);
console.log(JSON.stringify(typeof VESTUARIO));
""", "base.js", "corredor.js")
    assert r == "undefined"


def test_vestuario_js_solo_usa_tokens():
    t = (SITE / "vestuario.js").read_text(encoding="utf-8")
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(", t)


def test_los_colores_de_vestuario_js_existen_en_tokens():
    css = (SITE / "tokens.css").read_text(encoding="utf-8")
    texto = (SITE / "vestuario.js").read_text(encoding="utf-8")
    usados = {f"viaje-obj-{n}" for n in re.findall(r'\b[VO]\("([a-z0-9-]+)"\)', texto)} | {f"viaje-mono-{n}" for n in re.findall(r'MONO\("([a-z0-9-]+)"\)', texto)}
    usados |= set(re.findall(r"var\(--(viaje-[\w-]+)\)", texto))
    assert len(usados) > 30
    faltan = sorted(u for u in usados if f"--{u}:" not in css)
    assert not faltan, faltan


@con_node
def test_orden_de_pintar_tiene_las_mismas_ranuras_que_python_y_el_catalogo_va_por_parte_del_cuerpo():
    js = _node("console.log(JSON.stringify({o: VESTUARIO.ORDEN, r: Object.keys(VESTUARIO.COSAS).map((c) => VESTUARIO.ranuraDe(c))}));", "vestuario.js")
    assert sorted(js["o"]) == sorted(viaje.RANURAS) and len(set(js["o"])) == len(js["o"])
    # COSAS va por secciones de ranura en el orden de ORDEN (una sola sección por ranura, sin sección aparte por zona)
    vistas = [r for i, r in enumerate(js["r"]) if i == 0 or r != js["r"][i - 1]]
    assert len(vistas) == len(set(vistas)) and vistas == [r for r in js["o"] if r in vistas]
