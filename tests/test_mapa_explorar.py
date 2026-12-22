"""The explorer (`site/mapa_explorar.js`): gestures and limits on the real camera, names that never overlap and what each country costs."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from viaje import PAISES, cargar

SITE = Path(__file__).resolve().parent.parent / "site"
con_node = pytest.mark.skipif(not shutil.which("node"), reason="sin node")

SETUP = """
const T = (key, vars) => key + (vars ? JSON.stringify(vars) : "");
const fakeElement = () => {
  const listeners = {};
  return {
    addEventListener: (type, listener) => { (listeners[type] ||= []).push(listener); },
    getBoundingClientRect: () => ({ left: 0, top: 0, width: 400, height: 800 }),
    setPointerCapture() {},
    fire(type, event) { (listeners[type] || []).forEach((listener) => listener({ type, button: 0, detail: 1, preventDefault() {}, ...event })); },
  };
};
const box = { x: 0, y: 0, w: 1000, h: 1000 };
/** A camera over a 1000 x 1000 world on a 400 x 800 screen, with gestures on a fake element. */
const rig = (taps = false) => {
  const camera = MAPA_CAMARA.create({ width: 400, height: 800 });
  camera.clamp({ box, minZoom: 0.4, maxZoom: 8 });
  camera.centerOn({ x: 500, y: 500 }, 2);
  const element = fakeElement();
  const tapped = [];
  let changes = 0;
  MAPA_EXPLORAR.gestures(element, camera, { onChange: () => { changes += 1; }, onTap: (target) => { tapped.push(target); return taps; } });
  const at = (id, x, y, extra = {}) => ({ pointerId: id, clientX: x, clientY: y, ...extra });
  const down = (id, x, y, target = "map") => element.fire("pointerdown", at(id, x, y, { target }));
  const move = (id, x, y) => element.fire("pointermove", at(id, x, y));
  const up = (id, x, y) => element.fire("pointerup", at(id, x, y));
  const click = (x, y, time) => element.fire("click", { clientX: x, clientY: y, timeStamp: time, target: "map" });
  return { camera, element, tapped, down, move, up, click, changes: () => changes };
};
const state = (camera) => ({ cx: camera.state.cx, cy: camera.state.cy, zoom: camera.state.zoom });
"""


def _node(js):
    source = "".join((SITE / name).read_text(encoding="utf-8") for name in ("viaje_dibujos.js", "mapa_camara.js", "viaje_mapa.js", "mapa_explorar.js"))
    result = subprocess.run(["node", "-"], input=source + SETUP + js, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr[-1500:]
    return json.loads(result.stdout)


@con_node
def test_one_finger_drags_the_map_with_it():
    out = _node("""
const r = rig();
r.down(1, 100, 100); r.move(1, 140, 120); r.up(1, 140, 120);
console.log(JSON.stringify(state(r.camera)));
""")
    assert out == {"cx": 480, "cy": 490, "zoom": 2}


@con_node
def test_pinch_zooms_and_keeps_the_point_between_the_fingers():
    out = _node("""
const r = rig();
r.down(1, 100, 300); r.down(2, 200, 300);
const before = r.camera.toWorld({ x: 150, y: 300 });
r.move(1, 50, 300); r.move(2, 250, 300);
console.log(JSON.stringify({ before, after: r.camera.toWorld({ x: 150, y: 300 }), zoom: r.camera.state.zoom }));
""")
    assert out["zoom"] == pytest.approx(4)
    assert out["after"]["x"] == pytest.approx(out["before"]["x"]) and out["after"]["y"] == pytest.approx(out["before"]["y"])


@con_node
def test_lifting_the_second_finger_mid_pinch_does_not_jump():
    out = _node("""
const r = rig();
r.down(1, 100, 300); r.down(2, 200, 300); r.move(2, 260, 300); r.up(2, 260, 300);
const lifted = state(r.camera);
r.move(1, 100, 300);
const still = state(r.camera);
r.move(1, 110, 300);
console.log(JSON.stringify({ lifted, still, moved: state(r.camera) }));
""")
    assert out["still"] == out["lifted"]
    assert out["moved"]["zoom"] == out["lifted"]["zoom"]
    assert out["moved"]["cx"] == pytest.approx(out["lifted"]["cx"] - 10 / out["lifted"]["zoom"])


@con_node
def test_a_drag_or_a_pinch_is_not_a_tap():
    out = _node("""
const r = rig();
r.down(1, 100, 100); r.move(1, 130, 100); r.up(1, 130, 100); r.click(130, 100, 10);
r.down(1, 100, 100); r.down(2, 200, 100); r.up(2, 200, 100); r.up(1, 100, 100); r.click(100, 100, 20);
const none = r.tapped.length;
r.down(1, 100, 100, "city"); r.move(1, 103, 101); r.up(1, 103, 101); r.click(103, 101, 30);
console.log(JSON.stringify({ none, tapped: r.tapped, cx: r.camera.state.cx < 500 }));
""")
    assert out["none"] == 0 and out["tapped"] == ["city"]   # the target is the one under the finger when it went down


@con_node
def test_double_tap_zooms_in_and_the_wheel_too():
    out = _node("""
const r = rig();
const tap = (time) => { r.down(1, 200, 400); r.up(1, 200, 400); r.click(200, 400, time); };
tap(1000); tap(1200);
const twice = r.camera.state.zoom;
r.element.fire("wheel", { clientX: 200, clientY: 400, deltaY: -100 });
console.log(JSON.stringify({ twice, wheel: r.camera.state.zoom, changes: r.changes() }));
""")
    assert out["twice"] == 4 and out["wheel"] > 4 and out["changes"] == 2


@con_node
def test_the_view_never_leaves_the_country_and_centering_returns_to_me():
    out = _node("""
const limits = MAPA_EXPLORAR.zoomLimits({ width: 400, height: 800 }, box);
const r = rig();
r.down(1, 100, 100); r.move(1, 9000, 9000); r.up(1, 9000, 9000);
const corner = r.camera.viewBox();
r.element.fire("wheel", { clientX: 200, clientY: 400, deltaY: 100000 });
const far = r.camera.state.zoom;
r.camera.centerOn({ x: 300, y: 600 }, 4);
console.log(JSON.stringify({ limits, corner, far, centered: state(r.camera), levels: [500, 200, 100].map(MAPA_EXPLORAR.levelOf) }));
""")
    assert out["limits"]["minZoom"] == 0.4   # the whole box fits the screen
    assert out["corner"]["x"] == 0 and out["corner"]["y"] == 0 and out["far"] == 0.4
    assert out["centered"] == {"cx": 300, "cy": 600, "zoom": 4} and out["levels"] == [1, 2, 3]


def _trip(country, route_id, walked):
    """What /api/viaje sends for this country, as far as the explorer reads it."""
    data = cargar(country)
    routes = [{**route, "vista": {"nombres": [0, len(route["paradas"])], "datos": []}, "hecha": False} for route in data["rutas"]]
    route = next((r for r in routes if r["id"] == route_id), routes[0])
    d = {"pais": {"id": country, "nombre": data["nombre"]}, "rutas": routes,
         "mapa": {key: data[key] for key in ("inicio", "costa", "agua", "isla", "deco", "mar", "land_beyond")}}
    return json.dumps({"d": d, "ruta": route, "km": walked})


@con_node
@pytest.mark.parametrize("country", PAISES)
def test_each_country_is_light_and_its_names_never_overlap(country):
    out = _node(f"""
const args = {_trip(country, "", 20)};
const map = MAPA_EXPLORAR.build(args);
const places = args.d.rutas.flatMap((route) => route.paradas).map((stop) => stop.nombre);
const overlaps = [];
for (const widthKm of [1500, 900, 500, 380, 200, 140, 100, 50, 15]) {{
  const zoom = 390 / (widthKm * 200 / 111.32);
  const project = (p) => [p.lon * Math.cos(args.d.mapa.inicio.lat * Math.PI / 180) * 200 * zoom, -p.lat * 200 * zoom];
  const shown = map.places.filter((place, i) => zoom >= map.names[i]).map((place) => [place.nombre, ...project(place)]);
  shown.forEach(([a, ax, ay], i) => shown.slice(i + 1).forEach(([b, bx, by]) => {{
    if (Math.abs(ax - bx) < (a.length + b.length) * 3.2 - 0.01 && Math.abs(ay - by) < 13.99) overlaps.push([widthKm, a, b]);
  }}));
}}
console.log(JSON.stringify({{ svg: map.content, overlaps, places: map.places.length, expected: new Set([args.d.mapa.inicio.nombre, ...places]).size,
  first: map.places[0].nombre, start: args.d.mapa.inicio.nombre, firstZoom: map.names[0] }}));
""")
    elements = len(re.findall(r"<[a-zA-Z]", out["svg"]))
    print(f"{country}: {elements} SVG elements")
    assert elements <= 1100, elements   # the runners (up to about 100 more) are added on top
    assert out["overlaps"] == [] and out["places"] == out["expected"]
    assert out["first"] == out["start"] and out["firstZoom"] == 0


def test_every_country_goes_on_past_the_photo_coast():
    """A screen at the farthest zoom sees land, not sea, where the country goes on."""
    def inside(x, y, polygon):
        odd = False
        for (ax, ay), (bx, by) in zip(polygon, polygon[1:] + polygon[:1]):
            if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
                odd = not odd
        return odd

    beyond = {"yucatan": [(-90, 16), (-94, 17.5)], "holanda": [(10, 51), (5, 48)], "camino_primitivo": [(-5, 39), (-1.5, 42)]}
    for country, points in beyond.items():
        data = cargar(country)
        for lon, lat in points:
            assert not inside(lon, lat, data["costa"]), (country, lon, lat)
            assert any(inside(lon, lat, land) for land in data["land_beyond"]), (country, lon, lat)


def test_the_explorer_is_served_and_loaded_before_the_trip():
    from web.sitio import ESTATICOS_SITE
    index = (SITE / "index.html").read_text(encoding="utf-8")
    assert "mapa_explorar.js" in ESTATICOS_SITE
    assert index.index('href="viaje_mapa.js"') < index.index('href="mapa_explorar.js"') < index.index('href="viaje.js"')
