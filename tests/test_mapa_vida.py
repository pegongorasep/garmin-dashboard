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


def _close_views() -> list:
    """(country, `mapa`, the close views) of every route of the finished countries that opens close up, both directions."""
    out = []
    for country in DONE:
        data = viaje.cargar(country)
        mapa = web_viaje._mapa(data) | web_viaje._life(data, DAY)
        views = []
        for route in data["rutas"] + data["grupo"]:
            near = v.abre_cerca(data["inicio"], route)
            if not near:
                continue
            stops = len(route["paradas"])
            for direction in ("ida", "regreso"):
                for km in (0, route["paradas"][stops // 2]["km"]):
                    row = web_viaje._ruta(route)
                    row["vista"] = v.life_on_map(data["inicio"], row, mapa["vida"], direction) | {"cerca": near}
                    names = v.nombres_visibles(route, km, direction)
                    stops_named = [data["inicio"]["nombre"]] + [q["nombre"] for q in route["paradas"]]
                    painted = len({stops_named[i] for i in names})   # a round trip starts and ends in the same place
                    views.append({"x": row, "reg": direction == "regreso", "km": km, "names": names, "painted": painted})
        out.append((country, mapa, views))
    return out


@con_node
@pytest.mark.parametrize("width", [390, 320])
def test_zoomed_names_do_not_overlap_anywhere_the_window_can_be_dragged(width):
    checked = []
    for country, mapa, views in _close_views():
        if not views:
            continue
        result = _node(f"""
const mapa = {json.dumps(mapa)};
const width = {width};
const views = {json.dumps(views)};
const overlap = (a, b) => a[0] < b[2] && a[2] > b[0] && a[1] < b[3] && a[3] > b[1];
const out = views.map((view) => {{
  const d = {{ mapa, estado: "en_camino", ruta: null }};
  const z = VIAJE_MAPA.zoomDe(d, view.x, view.x.vista.cerca.ancho_km);
  const geo = {{ z, reg: view.reg, lejos: false, ancho: width, nombres: view.names, franja: 58 / width }};
  const svg = VIAJE_MAPA.mapaSVG({{ d, rs: [view.x], ruta: view.x, km: view.km, todo: false, alt: "", geo }});
  const boxes = (pattern) => [...svg.matchAll(pattern)].map((m) => m[1].split(" ").map(Number));
  const names = boxes(/<text class="v-lbl(?: v-no)?" [^>]*data-caja="([^"]+)"/g);
  const things = boxes(/<g class="mv-thing[^"]*" data-i="\\d+" data-ocupa="([^"]+)"/g);
  const buttons = [[400 - 110 / z, 390 - 45 / z, 400, 390], [400 - 72 / z, 390 - 145 / z, 400, 390]];
  const strip = geo.vb.bt;
  return {{
    id: view.x.id, reg: view.reg, km: view.km, expected: view.painted, names: names.length,
    clashes: names.flatMap((a, i) => names.slice(i + 1).filter((b) => overlap(a, b))).length,
    onThings: names.filter((a) => things.some((t) => overlap(a, t))).length,
    hidden: names.filter((a) => a[0] < 0 || a[2] > 400 || a[1] < strip || a[3] > 390 || buttons.some((b) => overlap(a, b))).length,
    thingsUnder: things.filter((a) => buttons.some((b) => overlap(a, b))).length,
  }};
}});
console.log(JSON.stringify(out));
""")
        for view in result:
            assert view["names"] == view["expected"], (country, view)
            assert not view["clashes"] and not view["onThings"] and not view["hidden"] and not view["thingsUnder"], (country, view)
        checked.append(country)
    assert {"holanda", "camino_primitivo"} <= set(checked)


# a full-size drag harness: the zoomed map of one route and direction, with the finger moving `dx, dy` pixels on a 360 px wide map
DRAG = """
const d = { mapa, estado: "en_camino", ruta: null };
const z = VIAJE_MAPA.zoomDe(d, x, x.vista.cerca.ancho_km);
const geo = { z, reg, lejos: false, ancho: 360, franja: 58 / 360, eje: "x" };   // `eje`: an old cached payload changes nothing
VIAJE_MAPA.mapaSVG({ d, rs: [x], ruta: x, km, todo: false, alt: "", geo });
const handlers = {};
const svg = { clientWidth: 360, viewBox: "", addEventListener: (type, fn) => { handlers[type] = fn; },
  setAttribute(name, value) { this[name] = value; } };
VIAJE_MAPA.arrastre(svg, geo);
const vb = geo.vb;
const middle = () => [vb.x + vb.w / 2, vb.y + (vb.h + vb.bt) / 2];
const perPixel = vb.w / 360;
const down = () => handlers.pointerdown({ button: 0, clientX: 0, clientY: 0, pointerId: 1 });
const to = (dx, dy) => handlers.pointermove({ clientX: dx, clientY: dy, pointerId: 1 });
const up = () => handlers.pointerup({ pointerId: 1 });
const drag = (dx, dy) => { down(); to(dx, dy); up(); return middle(); };
const distance = ([px, py]) => Math.min(...geo.muestras.slice(1).map(([bx, by], i) => {
  const [ax, ay] = geo.muestras[i];
  const along = Math.max(0, Math.min(1, ((px - ax) * (bx - ax) + (py - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2 || 1)));
  return Math.hypot(px - ax - (bx - ax) * along, py - ay - (by - ay) * along);
}));
const inFrame = () => vb.x >= -1e-6 && vb.y >= -1e-6 && vb.x + vb.w <= 400 + 1e-6 && vb.y + vb.h <= 390 + 1e-6;
"""
CORRIDOR = [("camino_primitivo", "santiago", "ida"), ("camino_primitivo", "santiago", "regreso"), ("holanda", "vuelta_holanda", "ida")]


def _drag(country: str, route_id: str, direction: str, script: str, km: float = 0) -> dict:
    data = viaje.cargar(country)
    route = next(r for r in data["rutas"] + data["grupo"] if r["id"] == route_id)
    mapa = web_viaje._mapa(data) | web_viaje._life(data, DAY)
    row = web_viaje._ruta(route)
    row["vista"] = v.life_on_map(data["inicio"], row, mapa["vida"], direction) | {"cerca": v.abre_cerca(data["inicio"], route)}
    values = {"mapa": mapa, "x": row, "reg": direction == "regreso", "km": km, "reachKm": v.DRAG_REACH_KM}
    head = "".join(f"const {name} = {json.dumps(value)};\n" for name, value in values.items())
    return _node(head + DRAG + """
const lat = mapa.inicio.lat;
const reach = reachKm / x.vista.cerca.ancho_km * vb.w;
""" + script)


def test_the_drag_reach_is_the_same_in_python_and_in_the_site():
    source = (SITE / "viaje_mapa.js").read_text(encoding="utf-8")
    assert int(re.search(r"const DRAG_REACH_KM = (\d+);", source).group(1)) == v.DRAG_REACH_KM == 22


def test_the_corner_of_the_buttons_is_the_same_in_python_and_in_the_site():
    source = (SITE / "viaje_mapa.js").read_text(encoding="utf-8")
    for name, box in (("PILL_CORNER", v.CLOSE_BUTTON), ("CENTER_CORNER", v.CENTER_BUTTON)):
        size = re.search(rf"const {name} = \[(\d+), (\d+)\];", source).groups()
        assert [int(n) for n in size] == [v.MAP_W - box[0], v.MAP_H - box[1]], name


@con_node
@pytest.mark.parametrize("country,route_id,direction", CORRIDOR)
def test_no_drag_takes_the_zoomed_map_away_from_the_route_or_out_of_the_frame(country, route_id, direction):
    result = _drag(country, route_id, direction, """
let seed = 7;
const random = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647 - 0.5; };
let farthest = 0;
let outside = 0;
let jump = 0;
for (let n = 0; n < 300; n++) {
  down();
  let [dx, dy] = [0, 0];
  const [stepX, stepY] = [random() * 60, random() * 60];
  for (let k = 0; k < 40; k++) {
    const before = middle();
    dx += stepX + random() * 4;
    dy += stepY + random() * 4;
    to(dx, dy);
    const after = middle();
    farthest = Math.max(farthest, distance(after));
    outside += inFrame() ? 0 : 1;
    if (k) jump = Math.max(jump, Math.hypot(after[0] - before[0], after[1] - before[1]) / perPixel);
  }
  up();
}
console.log(JSON.stringify({ farthest: farthest / reach, outside, jump }));
""")
    assert 0.99 < result["farthest"] <= 1 + 1e-6
    assert not result["outside"]
    assert result["jump"] < 90   # a move of at most 45 px slides; it never leaps across the map


@con_node
def test_a_drag_the_browser_cancels_does_not_leave_the_map_stuck():
    moved = _drag("camino_primitivo", "santiago", "ida", """
const seen = [];
down();
to(40, 0);
handlers.pointercancel({ pointerId: 1 });
seen.push(middle(), (to(90, 0), middle()));   // nothing after the cancel
seen.push(drag(-40, 0));
console.log(JSON.stringify(seen));
""", km=100)
    assert moved[0] == moved[1] and moved[2] != moved[1]


@con_node
@pytest.mark.parametrize("country,route_id,direction", CORRIDOR)
def test_a_drag_away_from_the_route_stops_at_the_reach_and_along_it_reaches_both_ends(country, route_id, direction):
    result = _drag(country, route_id, direction, """
const opened = middle();
const tapped = (drag(3, 3), svg.viewBox);
const away = [[9000, 0], [-9000, 0], [0, 9000], [0, -9000]].map(([dx, dy]) => distance(drag(dx, dy)) / reach);
// the finger pulls the window along the route, point by point, from one end to the other
const follow = (line) => {
  down();
  let [dx, dy] = [0, 0];
  line.forEach(([px, py]) => {
    const [cx, cy] = middle();
    dx += (cx - px) / perPixel;
    dy += (cy - py) / perPixel;
    to(dx, dy);
  });
  up();
  const [px, py] = line[line.length - 1];
  const [cx, cy] = middle();
  return [px > vb.x && px < vb.x + vb.w && py > vb.y + vb.bt && py < vb.y + vb.h, Math.hypot(cx - px, cy - py) / reach];
};
const ends = [follow(geo.muestras), follow([...geo.muestras].reverse())];
// inside the limit the window moves exactly what the finger moves, with no jump on the first drag
follow(geo.muestras.slice(0, Math.ceil(geo.muestras.length / 2)));
const before = middle();
const small = drag(-6, -4);
console.log(JSON.stringify({ tapped, away, ends, moved: [(small[0] - before[0]) / perPixel, (small[1] - before[1]) / perPixel] }));
""")
    assert result["tapped"] == ""   # under the threshold: not a drag, the viewBox is not touched
    assert all(share <= 1 + 1e-6 for share in result["away"]) and max(result["away"]) > 0.99
    assert all(seen and apart <= 1 for seen, apart in result["ends"]), result["ends"]
    assert result["moved"] == pytest.approx([6, 4], abs=0.01)


@con_node
@pytest.mark.parametrize("country,route_id,direction", CORRIDOR)
def test_every_thing_of_the_close_view_can_be_dragged_whole_into_view(country, route_id, direction):
    result = _drag(country, route_id, direction, """
const pr = (() => {
  // the projection of the map, from two places the line goes through
  const cam = VIAJE_MAPA.camino(x, mapa.inicio, (lon, latitude) => [lon, latitude]);
  const far = cam.N.findIndex(([lon, latitude]) => Math.abs(lon - cam.N[0][0]) > 0.2 && Math.abs(latitude - cam.N[0][1]) > 0.2);
  const [a, b] = [cam.N[0], cam.N[far]];   // a round trip ends where it starts, so not the last place
  const [p, q] = [geo.cam.N[0], geo.cam.N[far]];
  const sx = (q[0] - p[0]) / (b[0] - a[0]);
  const sy = (q[1] - p[1]) / (b[1] - a[1]);
  return (lon, latitude) => [p[0] + (lon - a[0]) * sx, p[1] + (latitude - a[1]) * sy];
})();
const things = MAPA_VIDA.things({ vida: mapa.vida, shown: x.vista.vida_cerca, pr, u: 1 / z, keepClear: [], screenWidth: 360 });
const lost = things.filter(({ box: [x0, y0, x1, y1] }) => {
  // from each point of the line, pull the window toward the thing
  return !geo.muestras.some(([px, py]) => {
    VIAJE_MAPA.ponerVB(svg, vb, px, py);
    drag((middle()[0] - (x0 + x1) / 2) / perPixel, (middle()[1] - (y0 + y1) / 2) / perPixel);
    return x0 >= vb.x && x1 <= vb.x + vb.w && y0 >= vb.y + vb.bt && y1 <= vb.y + vb.h;
  });
}).map((t) => t.index);
console.log(JSON.stringify({ lost, shown: things.length }));
""")
    assert not result["lost"] and result["shown"] >= 3, result


# frames are asked for by hand: `run(ms)` plays the pending one at that time
FRAMES = """
let pending = null;
globalThis.requestAnimationFrame = (f) => { pending = f; return 1; };
globalThis.cancelAnimationFrame = () => { pending = null; };
globalThis.calm = false;
globalThis.matchMedia = () => ({ matches: globalThis.calm });
const run = (time) => { const frame = pending; pending = null; frame(time); };
"""


@con_node
@pytest.mark.parametrize("country,route_id,direction", CORRIDOR)
def test_the_center_button_glides_back_to_the_opening_view_and_follows_again(country, route_id, direction):
    data = viaje.cargar(country)
    stops = next(r for r in data["rutas"] + data["grupo"] if r["id"] == route_id)["paradas"]
    result = _drag(country, route_id, direction, FRAMES + """
ponerCorredorFollow();
function ponerCorredorFollow() { geo.sigue = (P) => { geo.at = P; if (!geo.movido) VIAJE_MAPA.ponerVB(svg, vb, P[0], P[1]); }; }
VIAJE_MAPA.ponerVB(svg, vb, geo.at[0], geo.at[1]);
const opening = svg.viewBox;
drag(150, 120);
const dragged = svg.viewBox;
VIAJE_MAPA.recenter(svg, geo);
const before = svg.viewBox;
run(1000);
run(1150);
const halfway = svg.viewBox;
geo.sigue(geo.muestras[0]);   // the runner moves during the glide: the window is not yanked, it goes to where the runner is
const still = svg.viewBox === halfway;
geo.sigue([geo.C.en(km).q[0], geo.C.en(km).q[1]]);
run(1300);
const arrived = svg.viewBox;
const done = !pending && !geo.movido;
geo.sigue(geo.muestras[geo.muestras.length - 1]);
const followed = svg.viewBox !== arrived;
// reduced motion: at once
geo.at = geo.C.en(km).q;
globalThis.calm = true;
drag(-150, -120);
VIAJE_MAPA.recenter(svg, geo);
const atOnce = svg.viewBox === opening && !pending && !geo.movido;
// the finger wins over a glide in progress
globalThis.calm = false;
drag(150, 120);
VIAJE_MAPA.recenter(svg, geo);
drag(20, 20);
const stopped = !pending && geo.movido && !geo.stopGlide;
console.log(JSON.stringify({ opening, dragged, before, halfway, still, arrived, done, followed, atOnce, stopped }));
""", km=stops[len(stops) // 2]["km"])
    assert result["dragged"] != result["opening"] and result["before"] == result["dragged"]
    assert result["halfway"] not in (result["opening"], result["dragged"]) and result["still"]
    assert result["arrived"] == result["opening"]
    assert result["done"] and result["followed"] and result["atOnce"] and result["stopped"]


@con_node
def test_the_found_counter_is_remembered_per_account_on_the_phone():
    script = """
const store = {};
globalThis.localStorage = { getItem: (k) => (k in store ? store[k] : null), setItem: (k, v) => { store[k] = String(v); } };
let llave = 7;
globalThis.ui = () => ({ primer_inicio: { barras: { llave } } });
globalThis.h = (tag, attrs, ...children) => ({ tag, attrs, textContent: children.join(""), children });
const d = { pais: { id: "yucatan" }, mapa: { vida_total: 27, vida: [{ dibujo: "toh", nombre: "Pájaro toh", dato: "x" }] } };
const strip = () => MAPA_VIDA.strip(d).children[0].textContent;
const line = { textContent: "" };
const under = { querySelector: () => line };
const antes = strip();
MAPA_VIDA.discover({ d, strip: under }, "Pájaro toh");
const mismoTelefono = strip();
llave = 8;
const otraCuenta = strip();
llave = 7;
console.log(JSON.stringify({ antes, mismoTelefono, otraCuenta, guardado: store["encontradas-7"] }));
process.exit(0);
"""
    result = _node(script, files=("viaje_dibujos.js", "mapa_vida.js", *ART))
    assert '"n":0' in result["antes"] and '"n":1' in result["mismoTelefono"] and '"n":0' in result["otraCuenta"]
    assert result["guardado"] == '["yucatan|Pájaro toh"]'


# ── touch drag on the zoomed map: past the vertical limit and a dead margin, the page takes the scroll ──
STEP = """
const step = (state, dy, overshoot, can = true) => VIAJE_MAPA.handoffStep(state, { dy, overshoot, canScroll: () => can });
const fresh = { sign: 0, spent: 0, handed: false };
"""


@con_node
def test_handoff_waits_for_the_dead_margin_then_vibrates_once_and_follows_the_finger():
    out = _node(STEP + """
let r = step(fresh, 20, 20);
const first = [r.scroll, r.vibrate];
r = step(r.state, 25, 25);   // 45 px past the limit: 5 px over the 40 margin
const handed = [r.scroll, r.vibrate, r.state.handed];
r = step(r.state, 30, 0);
const follows = [r.scroll, r.vibrate];
r = step(r.state, -12, 0);   // the other way, same gesture: the page still follows
console.log(JSON.stringify({ first, handed, follows, back: [r.scroll, r.vibrate] }));
""")
    assert out["first"] == [0, False] and out["handed"] == [-5, True, True]
    assert out["follows"] == [-30, False] and out["back"] == [12, False]


@con_node
def test_handoff_resets_when_the_finger_turns_back_or_the_map_follows_again_and_never_without_room():
    out = _node(STEP + """
let r = step(fresh, 30, 30);
const turned = step(r.state, -30, -30);   // the other direction restarts the count
const followed = step(r.state, 10, 0);   // the map moved again
const full = step(step(fresh, 30, 30).state, 30, 30, false);   // the page cannot scroll that way
const sideways = step(fresh, 0, 0);
console.log(JSON.stringify({ turned: turned.state.spent, followed: followed.state.spent,
  full: [full.scroll, full.vibrate, full.state.handed], sideways: sideways.state }));
""")
    assert out["turned"] == 30 and out["followed"] == 0
    assert out["full"] == [0, False, False] and out["sideways"] == {"sign": 0, "spent": 0, "handed": False}


PAGE = """
globalThis.window = { scrollY: 300, innerHeight: 600, scrolled: 0, scrollBy(x, y) { this.scrolled += y; this.scrollY += y; } };
globalThis.document = { documentElement: { scrollHeight: 2000 } };
Object.defineProperty(globalThis, "navigator", { configurable: true, writable: true,
  value: { vibrate: () => { globalThis.buzzed = (globalThis.buzzed || 0) + 1; } } });
globalThis.requestAnimationFrame = () => 1;
globalThis.cancelAnimationFrame = () => {};
"""
TOUCH = """
const touchDown = () => handlers.pointerdown({ button: 0, clientX: 0, clientY: 0, pointerId: 1 });
const touchTo = (dx, dy, type = "touch") => handlers.pointermove({ clientX: dx, clientY: dy, pointerId: 1, pointerType: type });
"""


@con_node
def test_a_touch_drag_past_the_map_limit_hands_the_scroll_to_the_page_but_a_mouse_never_does():
    out = _drag("camino_primitivo", "santiago", "ida", PAGE + TOUCH + """
const pull = (type) => {
  window.scrolled = 0; globalThis.buzzed = 0;
  touchDown();
  let y = 0;
  for (let n = 0; n < 400; n++) { y += 4; touchTo(0, y, type); }   // a long drag down: the map hits its top
  handlers.pointerup({ pointerId: 1 });
  return [window.scrolled, globalThis.buzzed];
};
const touched = pull("touch");
const mouse = pull("mouse");
console.log(JSON.stringify({ touched, mouse }));
""")
    scrolled, buzzed = out["touched"]
    assert scrolled < -100 and buzzed == 1   # the page goes back up, one vibration
    assert out["mouse"] == [0, 0]


@con_node
def test_no_handoff_nor_vibration_when_the_page_is_already_at_that_end():
    out = _drag("camino_primitivo", "santiago", "ida", PAGE + TOUCH + """
window.scrollY = 0;   // at the top: a finger moving down would pull the page up
touchDown();
for (let n = 1; n <= 400; n++) touchTo(0, n * 4);
console.log(JSON.stringify([window.scrolled, globalThis.buzzed || 0]));
""")
    assert out == [0, 0]


@con_node
def test_a_sideways_touch_drag_never_hands_off():
    out = _drag("camino_primitivo", "santiago", "ida", PAGE + TOUCH + """
touchDown();
for (let n = 1; n <= 400; n++) touchTo(n * 4, 0);
console.log(JSON.stringify([window.scrolled, globalThis.buzzed || 0]));
""")
    assert out == [0, 0]


@con_node
def test_a_mostly_sideways_touch_drag_that_drifts_never_hands_off():
    out = _drag("camino_primitivo", "santiago", "ida", PAGE + TOUCH + """
touchDown();
for (let n = 1; n <= 400; n++) touchTo(n * 6, n * 2);
console.log(JSON.stringify([window.scrolled, globalThis.buzzed || 0]));
""")
    assert out == [0, 0]


@con_node
def test_the_native_app_vibrates_only_with_its_own_haptic():
    out = _drag("camino_primitivo", "santiago", "ida", PAGE + TOUCH + """
const kinds = [];
window.AhiApp = { vibra: (kind) => kinds.push(kind) };
globalThis.vibrarApp = (kind) => window.AhiApp.vibra(kind);
touchDown();
for (let n = 1; n <= 400; n++) touchTo(0, n * 4);
console.log(JSON.stringify([kinds, globalThis.buzzed || 0]));
""")
    assert out == [["toque"], 0]


@con_node
def test_lifting_a_moving_finger_glides_and_a_rested_one_does_not():
    out = _drag("camino_primitivo", "santiago", "ida", PAGE + """
let frames = 0;
globalThis.requestAnimationFrame = () => { frames += 1; return frames; };
window.addEventListener = () => {};
window.removeEventListener = () => {};
globalThis.sinMovimiento = () => false;
const lift = (wait) => {
  frames = 0;
  window.scrollY = 1000;
  handlers.pointerdown({ button: 0, clientX: 0, clientY: 0, pointerId: 1, timeStamp: 0 });
  for (let n = 1; n <= 400; n++) {
    handlers.pointermove({ clientX: 0, clientY: n * 4, pointerId: 1, pointerType: "touch", timeStamp: n * 10 });
  }
  handlers.pointerup({ pointerId: 1, timeStamp: 4000 + wait });
  return frames;
};
console.log(JSON.stringify([lift(10), lift(300)]));
""")
    assert out == [1, 0]
