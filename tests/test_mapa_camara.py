"""Map camera (`site/mapa_camara.js`): pure math, run in node."""
import json
import subprocess

from test_sitio_arte import SITE, con_node

from web.sitio import ESTATICOS_SITE

SETUP = """
const limits = { box: { x: 0, y: 0, w: 1000, h: 500 }, minZoom: 0.5, maxZoom: 8 };
const camera = (extra = {}) => MAPA_CAMARA.create({ width: 400, height: 200, ...extra });
"""


def _node(js):
    source = (SITE / "mapa_camara.js").read_text(encoding="utf-8")
    result = subprocess.run(["node", "-"], input=source + SETUP + js, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr[-1500:]
    return json.loads(result.stdout)


@con_node
def test_fit_centers_the_box_and_respects_padding_and_zoom_limits():
    result = _node("""
const free = camera().fit({ x: 100, y: 100, w: 200, h: 50 });
const padded = camera().fit({ x: 100, y: 100, w: 200, h: 50 }, 50);
const tiny = camera({ limits }).fit({ x: 500, y: 250, w: 1, h: 1 });
console.log(JSON.stringify([free.viewBox(), padded.state.zoom, tiny.state.zoom]));
""")
    assert result == [{"x": 100, "y": 75, "w": 200, "h": 100}, 1.5, 8]


@con_node
def test_pan_follows_the_finger_and_never_leaves_the_limits():
    result = _node("""
const view = camera({ limits }).centerOn({ x: 500, y: 250 }, 2);
view.panBy(20, -10);
const moved = view.viewBox();
view.panBy(1e6, 1e6);
const corner = view.viewBox();
view.panBy(-1e6, -1e6);
console.log(JSON.stringify([moved, corner, view.viewBox()]));
""")
    assert result == [{"x": 390, "y": 205, "w": 200, "h": 100}, {"x": 0, "y": 0, "w": 200, "h": 100}, {"x": 800, "y": 400, "w": 200, "h": 100}]


@con_node
def test_zoom_keeps_the_point_under_the_fingers():
    result = _node("""
const view = camera({ limits }).centerOn({ x: 500, y: 250 }, 1);
const finger = { x: 100, y: 50 };
const before = view.toWorld(finger);
view.zoomAt(finger, 2);
console.log(JSON.stringify([before, view.toWorld(finger), view.toScreen(before), view.state.zoom, view.zoomAt(finger, 1000).state.zoom]));
""")
    assert result == [{"x": 400, "y": 200}, {"x": 400, "y": 200}, {"x": 100, "y": 50}, 2, 8]


@con_node
def test_clamp_centers_a_box_narrower_than_the_view_and_resize_changes_the_view():
    result = _node("""
const view = camera().clamp({ box: { x: 10, y: 20, w: 100, h: 1000 }, minZoom: 1, maxZoom: 1 });
view.centerOn({ x: 999, y: 0 });
const narrow = view.viewBox();
view.resize(50, 400).clamp();
console.log(JSON.stringify([narrow, view.viewBox()]));
""")
    assert result == [{"x": -140, "y": 20, "w": 400, "h": 200}, {"x": 35, "y": 20, "w": 50, "h": 400}]


def test_the_camera_is_served_and_loads_before_the_map():
    assert "mapa_camara.js" in ESTATICOS_SITE
    index = (SITE / "index.html").read_text(encoding="utf-8")
    assert index.index('href="mapa_camara.js"') < index.index('href="viaje_mapa.js"')
