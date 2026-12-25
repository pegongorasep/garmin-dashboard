"""Hoy/Viajes bottom strip: when cards are hidden off one edge the strip says so (data-mas-izq / data-mas-der), and the CSS fades that edge."""
import json
import re
import subprocess

from test_sitio_arte import DOM, SITE, con_node


def _node(js):
    fuente = "".join((SITE / f).read_text(encoding="utf-8") for f in ("base.js", "iconos.js", "componentes.js", "componentes_nav.js"))
    r = subprocess.run(["node"], input=DOM + fuente + js, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


@con_node
def test_the_strip_flags_the_edges_that_hide_cards():
    r = _node("""
Nodo.prototype.replaceChildren = function (...x) { this.hijos = x; };
const items = ["a", "b", "c", "d"].map((id) => ({ id, titulo: id, linea: "", caras: [], mas: 0 }));
const caja = DS.selectorGrupos({ items, actual: "a", etiqueta: "x", nuevo: { texto: "Nuevo", alElegir() {} } });
Object.assign(caja, { clientWidth: 300, scrollWidth: 500, scrollLeft: 0 });
const ver = () => { caja.actualizarBordes(); return [caja.dataset.masIzq, caja.dataset.masDer]; };
const salida = [ver()];
caja.scrollLeft = 100; salida.push(ver());
caja.scrollLeft = 200; salida.push(ver());
caja.scrollWidth = 300; caja.scrollLeft = 0; salida.push(ver());   // everything fits: no fade
console.log(JSON.stringify(salida));
""")
    assert r == [["false", "true"], ["true", "true"], ["true", "false"], ["false", "false"]]


def test_the_css_fades_only_the_flagged_edges():
    css = (SITE / "componentes.css").read_text()
    assert re.search(r'\.selector-grupos\[data-mas-izq="true"\]', css) and re.search(r'\.selector-grupos\[data-mas-der="true"\]', css)
    assert "mask-image" in css[css.index(".selector-grupos {"):css.index(".sg-tarjeta {")]


def test_the_faded_edge_never_shows_the_page_behind_the_fixed_bars():
    """The mask makes the strip's own background transparent at the faded edge: the fixed container behind it must be opaque,
    or the feed (avatars, text) shows through the bottom bar."""
    css = (SITE / "componentes.css").read_text()
    rule = re.search(r"#barras-fijas \{([^}]*)\}", css).group(1)
    assert "background: var(--page)" in rule


@con_node
def test_tapping_a_card_does_not_recentre_the_strip_but_painting_does():
    r = _node("""
Nodo.prototype.replaceChildren = function (...x) { this.hijos = x; };
const pedidos = [];
Nodo.prototype.scrollIntoView = function (o) { pedidos.push(o.inline); };
Nodo.prototype.addEventListener = function (tipo, f) { if (tipo === "click") this.alTocar = f; };
const items = ["a", "b"].map((id) => ({ id, titulo: id, linea: "", caras: [], mas: 0 }));
const caja = DS.selectorGrupos({ items, actual: "a", etiqueta: "x", onCambio() {} });
const painted = pedidos.splice(0);
caja.hijos.find((c) => c.attrs["data-id"] === "b").alTocar();
console.log(JSON.stringify([painted, pedidos]));
""")
    assert r == [["center"], ["nearest"]]
