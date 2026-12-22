"""The tappable life of the map on the site (site/mapa_vida*.js), run with node: every thing of the finished countries has its drawing and
reaction, the drawings take the boxes Python reserved, the balloon never covers what reacts, and a tap counts."""
import json
import re
import shutil
import subprocess
from datetime import date

import pytest

import viaje
from dashboard import viaje as v
from test_sitio_arte import SITE
from web import viaje as web_viaje
from web.sitio import ESTATICOS_SITE

con_node = pytest.mark.skipif(not shutil.which("node"), reason="node no está")

DONE = ["yucatan", "holanda", "camino_primitivo"]   # countries with their art: add yours here
ART = [f"mapa_vida_{country}.js" for country in DONE]
CSS = (SITE / "viaje.css").read_text(encoding="utf-8")
DAY = date(2026, 12, 22)


def _node(script: str, files=("mapa_camara.js", "viaje_dibujos.js", "mapa_vida.js", *ART, "viaje_mapa.js")) -> dict:
    source = "".join((SITE / name).read_text(encoding="utf-8") for name in files)
    stubs = "globalThis.T = (key, values) => key + (values ? JSON.stringify(values) : '');\n"
    run = subprocess.run(["node", "-"], input=stubs + source + script, capture_output=True, text=True)
    assert run.returncode == 0, run.stderr[-1500:]
    return json.loads(run.stdout)


def _catalogs() -> dict:
    return _node("""console.log(JSON.stringify({
  drawings: Object.fromEntries(Object.entries(MAPA_VIDA.drawings).map(([k, d]) => [k, { size: d.size, art: d.art }])),
  places: Object.fromEntries(Object.entries(MAPA_VIDA.places).map(([k, p]) => [k, p.over])),
}));""")


def _used() -> tuple[set, set]:
    """(extras as (dibujo, reaccion), reacting places as (place drawing, reaccion)) of the finished countries."""
    extras, places = set(), set()
    for country in DONE:
        data = viaje.cargar(country)
        extras |= {(item["dibujo"], item["reaccion"]) for item in data["vida"]}
        stops = [data["inicio"]] + [q for key in ("paradas", "rutas", "rutas_caminata", "grupo", "grupo_caminata")
                                    for entry in data.get(key, []) for q in entry.get("paradas", [])]
        places |= {(q["dibujo"], q["reaccion"]) for q in stops if "reaccion" in q}
    return extras, places


def _parts(reaction: str) -> list:
    """The parts of a drawing that the CSS of this reaction moves."""
    return re.findall(rf"\.mv-go\.r-{reaction} \.(mv-[a-z0-9]+)", CSS)


def _moves(art: str, reaction: str) -> bool:
    return any(re.search(rf'class="[^"]*\b{part}\b', art) for part in _parts(reaction))


@con_node
def test_every_thing_of_the_finished_countries_has_art_and_a_reaction_and_no_art_is_orphan():
    catalogs, (extras, places) = _catalogs(), _used()
    assert set(catalogs["drawings"]) == {drawing for drawing, _ in extras}
    assert set(catalogs["places"]) == {f"{drawing}:{reaction}" for drawing, reaction in places}
    for drawing, reaction in extras:
        assert _moves(catalogs["drawings"][drawing]["art"], reaction), (drawing, reaction)
    for drawing, reaction in places:
        assert _moves(catalogs["places"][f"{drawing}:{reaction}"], reaction), (drawing, reaction)


@con_node
def test_each_drawing_takes_the_box_python_reserved():
    for name, drawing in _catalogs()["drawings"].items():
        assert tuple(drawing["size"]) == v.DRAWING_BOXES[name], name


@con_node
def test_drawings_use_only_token_colors_and_the_files_are_served():
    catalogs = _catalogs()
    for art in [d["art"] for d in catalogs["drawings"].values()] + list(catalogs["places"].values()):
        colors = re.findall(r'(?:fill|stroke)="([^"]+)"', art)
        assert colors and all(c == "none" or c.startswith("var(--") for c in colors), colors
    index = (SITE / "index.html").read_text(encoding="utf-8")
    for name in ("mapa_vida.js", *ART):
        assert name in ESTATICOS_SITE and f'href="{name}"' in index


def _payload(country: str) -> tuple[dict, list]:
    """(`mapa` as the API sends it, every route/direction/view to paint as {x, reg, close})."""
    data = viaje.cargar(country)
    mapa = web_viaje._mapa(data) | web_viaje._life(data, DAY)
    views = []
    for route in data["rutas"]:
        for direction in ("ida", "regreso"):
            row = web_viaje._ruta(route)
            near = v.abre_cerca(data["inicio"], route)
            row["vista"] = v.life_on_map(data["inicio"], row, mapa["vida"], direction) | {"cerca": near}
            for close in ([False, True] if "vida_cerca" in row["vista"] else [False]):
                views.append({"x": row, "reg": direction == "regreso", "close": close})
    return mapa, views


PAINT = """
const paint = (view) => {
  const d = { mapa, estado: "en_camino", ruta: null };
  const geo = { z: view.close ? VIAJE_MAPA.zoomDe(d, view.x, view.x.vista.cerca.ancho_km) : 1, reg: view.reg, lejos: false, ancho: width,
    datos: [mapa.inicio, ...view.x.paradas].map(() => ({ dato: "x" })) };
  return { svg: VIAJE_MAPA.mapaSVG({ d, rs: [view.x], ruta: view.x, km: 0, todo: false, alt: "", geo }), geo };
};
const rects = (svg, name) => [...svg.matchAll(new RegExp(`<rect class="${name}" x="([-0-9.]+)" y="([-0-9.]+)" width="([-0-9.]+)"`
  + ` height="([-0-9.]+)"`, "g"))].map((m) => [+m[1], +m[2], +m[1] + +m[3], +m[2] + +m[4]]);
const height = (w) => 9 + 16 * (1 + Math.ceil(110 / (w / 6.4)));
"""


@con_node
@pytest.mark.parametrize("width", [390, 320])
@pytest.mark.parametrize("country", DONE)
def test_the_balloon_never_covers_what_reacts(country, width):
    mapa, views = _payload(country)
    result = _node(PAINT + f"""
const mapa = {json.dumps(mapa)};
const width = {width};
const views = {json.dumps(views)};
let placed = 0;
let below = 0;
const covering = [];
for (const view of views) {{
  const {{ svg, geo }} = paint(view);
  const vb = svg.match(/viewBox="([^"]+)"/)[1].split(" ").map(Number);
  const k = width / vb[2];
  const box = {{ width, height: width * 390 / 400 }};
  for (const stage of rects(svg, "mv-stage")) {{
    const px = [(stage[0] - vb[0]) * k, (stage[1] - vb[1]) * k, (stage[2] - vb[0]) * k, (stage[3] - vb[1]) * k];
    const spot = MAPA_VIDA.placeBalloon(px, box, [], height);
    if (!spot) {{
      below += 1;
      continue;
    }}
    placed += 1;
    const over = spot.left < px[2] && spot.left + spot.width > px[0] && spot.top < px[3] && spot.top + spot.height > px[1];
    const out = spot.left < 0 || spot.top < 0 || spot.left + spot.width > box.width || spot.top + spot.height > box.height;
    if (over || out) covering.push([view.x.id, spot, px]);
  }}
}}
console.log(JSON.stringify({{ placed, below, covering }}));
""")
    assert not result["covering"], result["covering"][:3]
    assert result["placed"] > 50


@con_node
@pytest.mark.parametrize("country", DONE)
def test_the_things_shown_are_python_s_and_do_not_cover_each_other_or_the_names(country):
    mapa, views = _payload(country)
    result = _node(PAINT + f"""
const mapa = {json.dumps(mapa)};
const width = 360;
const views = {json.dumps(views)};
const overlap = (a, b) => a[0] < b[2] && a[2] > b[0] && a[1] < b[3] && a[3] > b[1];
const out = views.map((view) => {{
  const {{ svg }} = paint(view);
  const shown = [...svg.matchAll(/<g class="mv-thing[^"]*" data-i="(\\d+)" data-ocupa="([^"]+)"/g)];
  const boxes = shown.map((m) => m[2].split(" ").map(Number));
  const names = [...svg.matchAll(/data-caja="([^"]+)"/g)].map((m) => m[1].split(" ").map(Number));
  return {{
    id: view.x.id, close: view.close, shown: shown.map((m) => Number(m[1])),
    wanted: view.x.vista[view.close ? "vida_cerca" : "vida"],
    clashes: boxes.flatMap((a, i) => boxes.slice(i + 1).filter((b) => overlap(a, b))).length,
    names: boxes.filter((a) => names.some((n) => overlap(a, n))).length,
  }};
}});
console.log(JSON.stringify(out));
""")
    assert sum(len(view["shown"]) for view in result) > 20
    for view in result:
        assert set(view["shown"]) <= set(view["wanted"]), view
        assert not view["clashes"] and not view["names"], view


@con_node
def test_a_thing_under_a_repeat_button_or_the_km_is_not_painted():
    result = _node("""
const vida = [{ dibujo: "toh", lon: 0, lat: 0, nombre: "a", dato: "b", reaccion: "fly" },
  { dibujo: "nothing", lon: 0, lat: 0, nombre: "c", dato: "d", reaccion: "fly" }];
const ask = (keepClear) => MAPA_VIDA.things({ vida, shown: [0, 1, 7], pr: () => [100, 100], keepClear }).map((t) => t.index);
console.log(JSON.stringify([ask([]), ask([{ x0: 95, y0: 80, x1: 140, y1: 120 }]), ask([null, { x0: 300, y0: 300, x1: 340, y1: 340 }])]));
""")
    assert result == [[0], [], [0]]


@con_node
def test_a_country_without_art_stays_as_before():
    mapa, views = _payload("holanda")
    mapa["vida"] = [item | {"dibujo": "nowhere"} for item in mapa["vida"]]   # a country nobody has drawn yet
    result = _node(PAINT + f"""
const mapa = {json.dumps(mapa)};
const width = 360;
const view = {json.dumps(views[0])};
const {{ svg }} = paint(view);
console.log(JSON.stringify([svg.includes("mv-thing"), MAPA_VIDA.strip({{ mapa, pais: {{ id: "nowhere" }} }})]));
""")
    assert result == [False, None]


@con_node
def test_a_tap_reacts_counts_and_puts_the_balloon_under_the_map_when_it_does_not_fit():
    result = _node("""
globalThis.h = (tag, attrs, ...children) => ({ tag, attrs, textContent: children.join(""), children });
const classes = new Set();
const node = () => ({ classList: { add: (c) => classes.add(c), remove: (...c) => c.forEach((x) => classes.delete(x)) },
  style: {}, append() {}, setAttribute() {}, offsetHeight: 80 });
globalThis.document = { createElement: node };
let uno = null;
globalThis.DS = { globoUno: (g) => { uno = g; return () => {}; } };
const rect = (width, heightPx) => () => ({ left: 0, top: 0, right: width, bottom: heightPx, width, height: heightPx });
const handlers = {};
const svg = { addEventListener: (type, f) => { handlers[type] = f; }, querySelectorAll: () => [] };
const shown = [];
const host = { appendChild: () => {}, querySelectorAll: () => [], getBoundingClientRect: rect(200, 120) };
const line = { textContent: "" };
const under = { appendChild: (n) => shown.push(n), querySelector: () => line };
const thing = { ...node(), getAttribute: () => "0", getBoundingClientRect: rect(200, 120), querySelector: () => null };
const d = { pais: { id: "yucatan" }, mapa: { vida_total: 27, vida: [{ dibujo: "toh", nombre: "Pájaro toh", dato: "x" }] } };
const strip = MAPA_VIDA.strip(d);
MAPA_VIDA.wire(host, svg, under, d);
let stopped = 0;
const event = { target: { closest: (s) => (s === ".mv-thing" ? thing : null) }, stopPropagation: () => { stopped += 1; }, preventDefault() {} };
handlers.click(event);
handlers.click(event);
handlers.keydown({ ...event, key: "Enter" });
console.log(JSON.stringify({ strip: strip.attrs.class, start: strip.children[0].textContent, line: line.textContent, go: classes.has("mv-go"),
  below: classes.has("mv-below"), shown: shown.length, uno: !!uno, stopped }));
process.exit(0);
""", files=("viaje_dibujos.js", "mapa_vida.js", *ART))
    assert result["strip"] == "mv-strip" and '"n":0,"m":27' in result["start"] and '"n":1,"m":27' in result["line"]
    assert result["go"] and result["below"] and result["uno"] and result["shown"] == 3 and result["stopped"] == 2


def test_only_transform_and_opacity_move_and_the_counter_has_a_fixed_height():
    frames = re.findall(r"@keyframes mv-[a-z]+ \{(.*)\}(?:\n  .*\})?", CSS)
    assert frames
    for frame in frames:
        assert set(re.findall(r"([a-z-]+):", frame)) <= {"transform", "opacity"}, frame
    assert re.search(r"\.mv-count \{[^}]*height: 1\.6em", CSS)
