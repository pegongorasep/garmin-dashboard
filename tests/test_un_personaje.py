"""P6 «Un solo personaje»: el monito sin ropa se viste como el logo, el horizonte del monito grande, los tres arreglos de Viajes (node + CSS)."""
import json
import re

from scripts import iconos_pwa
from test_sitio_arte import SITE, con_node
from test_sitio_cabezones import _node

ROOT = SITE.parent


def _token(name):
    def walk(node):
        if isinstance(node, dict):
            if node.get("name") == name:
                yield node["value"]
            for v in node.values():
                yield from walk(v)
        elif isinstance(node, list):
            for v in node:
                yield from walk(v)
    return next(walk(json.loads((ROOT / "diseno" / "tokens.json").read_text(encoding="utf-8"))))


def test_default_monito_tokens_are_the_logo_colours():
    for name, colour in (("viaje-mono-cabeza", iconos_pwa.HEAD), ("viaje-mono-camiseta", iconos_pwa.BODY)):
        value = _token(name)
        assert value["claro"] == value["oscuro"] == iconos_pwa.hexa(colour)
        assert f"--{name}: {iconos_pwa.hexa(colour)}" in (SITE / "tokens.css").read_text(encoding="utf-8")


@con_node
def test_default_monito_looks_like_the_logo_and_choices_still_win():
    r = _node("""
const pintados = (svg) => todos(svg).map((n) => n.attrs || {});
const colores = (svg) => pintados(svg).flatMap((a) => [a.fill, a.stroke]).filter(Boolean);
const caso = (quien, cuerpo = "monito") => { const svg = new Nodo("svg"); CORREDOR[cuerpo](svg, quien).pose("quieto"); return colores(svg); };
console.log(JSON.stringify({ solo: caso({}), grupo: caso({ color: "var(--viaje-g3)" }), foto: caso({ foto: "/f.jpg" }), figura: caso({}, "figura") }));
""", "corredor.js")
    for key in ("solo", "figura"):
        assert "var(--viaje-mono-cabeza)" in r[key] and "var(--viaje-mono-camiseta)" in r[key], key
        assert "var(--accent)" not in r[key]
    assert "var(--viaje-g3)" in r["grupo"] and "var(--viaje-mono-cabeza)" not in r["grupo"]   # a group colour keeps each head apart
    assert "var(--viaje-mono-camiseta)" in r["grupo"]
    assert "var(--accent)" in r["foto"] and "var(--viaje-mono-cabeza)" not in r["foto"]       # photo: unchanged ring


@con_node
def test_chosen_clothes_are_still_drawn_over_the_default():
    r = _node("""
const id = Object.keys(VESTUARIO.COSAS).find((k) => VESTUARIO.ranuraDe(k) === "cabeza") || Object.keys(VESTUARIO.COSAS)[0];
const svg = new Nodo("svg"); CORREDOR.monito(svg, { viste: [id] }).pose("quieto");
console.log(JSON.stringify({ id, hay: todos(svg).some((n) => (n.attrs || {})["data-pieza"] === id) }));
""", "vestuario.js", "corredor.js")
    assert r["hay"] is True


@con_node
def test_horizon_draws_the_next_landmark_or_stays_neutral():
    r = _node("""
const ver = (id) => { const svg = new Nodo("svg"); CORREDOR.horizonte(svg, id); const t = todos(svg);
  return { lugar: t.some((n) => (n.attrs || {}).class === "v-horizonte-lugar"), html: (t.find((n) => n.innerHTML) || {}).innerHTML || "",
    colores: t.flatMap((n) => [(n.attrs || {}).fill, (n.attrs || {}).stroke]).filter(Boolean) }; };
console.log(JSON.stringify({ faro: ver("faro"), neutro: ver(""), raro: ver("no_existe"), dib: DIBUJOS.dib("faro") }));
""", "viaje_dibujos.js", "corredor.js")
    assert r["faro"]["lugar"] and r["faro"]["html"] == r["dib"] != ""
    assert not r["neutro"]["lugar"] and not r["raro"]["lugar"]   # no trip, or an id without a drawing: the neutral horizon
    for caso in ("faro", "neutro"):
        assert all(c == "none" or c.startswith("var(--viaje-") for c in r[caso]["colores"]), r[caso]["colores"]
    assert {"var(--viaje-cielo)", "var(--viaje-tierra)", "var(--viaje-colina)"} <= set(r["neutro"]["colores"])


def test_the_stage_blocks_use_the_horizon_and_not_the_flat_green():
    viajes = (SITE / "vista_viajes.js").read_text(encoding="utf-8")
    assert 'CORREDOR.horizonte(svg, v.estado === "en_camino" && v.falta ? v.falta.dibujo : "")' in viajes
    assert "CORREDOR.horizonte(escena)" in (SITE / "vista_monito.js").read_text(encoding="utf-8")
    styles = (SITE / "styles.css").read_text(encoding="utf-8")
    for selector in (".tv-mono {", ".mm-escena {"):
        linea = next(x for x in styles.splitlines() if x.startswith(selector))
        assert "var(--viaje-cielo)" in linea and "background: var(--viaje-tierra)" not in linea
    assert re.search(r"\.tv-mono \{[^}]*height: 190px", styles)   # fixed height, as before


def test_python_gives_the_drawing_of_the_next_place():
    from web import viaje_estado
    ruta = {"km": 35, "paradas": [{"nombre": "Dzibilchaltún", "km": 18, "dibujo": "templo"}, {"nombre": "Progreso", "km": 35, "dibujo": "faro"},
                                  {"nombre": "Sin dibujo", "km": 40}]}
    assert viaje_estado.camino_de(ruta, 10)["falta"] == {"lugar": "Dzibilchaltún", "km": 8.0, "dibujo": "templo"}
    assert viaje_estado.camino_de({**ruta, "km": 41}, 36)["falta"]["dibujo"] == ""   # a place without a drawing: a default, never a missing key


def test_first_steps_are_stamps_with_the_same_reserved_heights():
    css = (SITE / "componentes.css").read_text(encoding="utf-8")
    assert "pi-barras" not in css and "ahi-sube" not in css and "BARRAS_LOGO" not in (SITE / "componentes.js").read_text(encoding="utf-8")
    assert ".pi-compacta { grid-template-rows: 45px 44px; }" in css   # the compact card keeps its height
    assert re.search(r"\.pi-sellos \{[^}]*height: 72px", css) and re.search(r"\.pi-espera \.pi-sellos \{[^}]*height: 141px", css)
    assert re.search(r"\.pi-compacta \.pi-sellos \{[^}]*height: 45px", css)
    assert "web.primer_inicio" not in css and "def _barras" in (ROOT / "web" / "primer_inicio.py").read_text(encoding="utf-8")   # data shape kept


def test_viajes_leftovers_never_cut_the_text():
    styles = (SITE / "styles.css").read_text(encoding="utf-8")
    linea = next(x for x in styles.splitlines() if x.startswith(".hoy-fila-mas .hoy-linea"))
    assert "white-space: normal" in linea and "min-height: 44px" in linea and "ellipsis" not in linea   # the whole line; the button wraps below if both do not fit
    assert "flex-wrap: wrap" in next(x for x in styles.splitlines() if x.startswith(".hoy-fila-mas {"))
    nuevo = next(x for x in (SITE / "componentes.css").read_text(encoding="utf-8").splitlines() if x.startswith(".sg-nuevo .sg-t"))
    assert "white-space: normal" in nuevo and "overflow: visible" in nuevo                            # «Nuevo viaje» whole, on two lines
    assert ".tv-pas.tv-pas-vacio { grid-template-rows: 22px 22px; gap: 0; }" in styles
    assert 'pas.classList.add("tv-pas-vacio")' in (SITE / "vista_viajes.js").read_text(encoding="utf-8")


def test_store_screenshot_anchor_of_viajes_exists_in_both_languages():
    screens = json.loads((ROOT / "apps" / "screenshots" / "ios" / "screens.json").read_text(encoding="utf-8"))
    anchors = next(s for s in screens if s["name"] == "02_Viajes")["anchors"]
    es, en = (ROOT / "i18n" / "es.yaml").read_text(encoding="utf-8"), (ROOT / "i18n" / "en.yaml").read_text(encoding="utf-8")
    assert f'sitio.tuviaje.semana: "{anchors["es-MX"]}"' in es and f'sitio.tuviaje.semana: "{anchors["en-US"]}"' in en
