"""Map life (docs/PLAN_MAPA.md): `reacciones` and `vida` of a country's yaml, their validation, which extras each map shows and what the
screen gets."""
import copy
import json
import re
import shutil
import subprocess
from datetime import date, timedelta
from types import SimpleNamespace

import pytest
import yaml

import viaje
from dashboard import viaje as v
from web import viaje as web_viaje

DAY = date(2026, 12, 22)
RAW = yaml.safe_load((viaje.CARPETA / "yucatan.yaml").read_text(encoding="utf-8"))


def life_of(country="yucatan", lang="es", day=DAY):
    return viaje.vida_del_dia(viaje.cargar(country, lang), day)


def routes_of(country):
    data = viaje.cargar(country)
    return data, data["rutas"] + data["grupo"]


def directions_of(data, route):
    return v.SENTIDOS if v.tiene_regreso(data["inicio"]["id"], route) else ["ida"]


def rejects(change, message):
    raw = copy.deepcopy(RAW)
    change(raw)
    with pytest.raises(viaje.ViajeError, match=message):
        viaje.validar(raw, "yucatan")


def by_drawing(raw, drawing):
    return next(x for x in raw["vida"] if x["dibujo"] == drawing)


@pytest.mark.parametrize("country", viaje.PAISES)
def test_each_country_has_its_extras_and_most_places_react(country):
    data, routes = routes_of(country)
    items = life_of(country)
    places = {data["inicio"]["id"]} | {p["id"] for r in routes for p in r["paradas"]}
    assert 10 <= len(items) <= 14 and len({x["dibujo"] for x in items}) == len(items)
    assert len(data["reacciones"]) >= 0.75 * len(places)
    assert data["inicio"]["reaccion"] and data["inicio"]["dato"]


@pytest.mark.parametrize("country", viaje.PAISES)
def test_start_is_the_only_place_that_brings_its_own_fact(country):
    """The others reuse the wardrobe fact of the balloon."""
    data, routes = routes_of(country)
    own = {p["id"] for r in routes for p in r["paradas"] if "dato" in p} - {data["inicio"]["id"]}
    assert not own
    assert set(data["reacciones"]) - {data["inicio"]["id"]} <= set(viaje.vestuario(country)["lugares"])


@pytest.mark.parametrize("country", viaje.PAISES)
def test_every_drawing_has_a_size_and_every_thing_is_on_land_or_sea_as_declared(country):
    data = viaje.cargar(country)
    for item in data["vida"]:
        assert item["dibujo"] in v.DRAWING_BOXES
        for point in item["puntos"]:
            assert viaje.on_land(data, *point) == (item["en"] == "tierra"), item["dibujo"]


@pytest.mark.parametrize("country", viaje.PAISES)
def test_every_extra_shows_in_some_map(country):
    data, routes = routes_of(country)
    seen = set()
    for day in (DAY + timedelta(days=i) for i in range(viaje.LIFE_HIDEOUTS)):
        items = life_of(country, day=day)
        today = set()
        for route in routes:
            for indices in v.life_on_map(data["inicio"], route, items).values():
                today |= {items[i]["dibujo"] for i in indices}
        assert {x["dibujo"] for x in items if x.get("sorpresa") == "alux"} <= today   # every hideout can be found
        seen |= today
    assert {x["dibujo"] for x in life_of(country)} <= seen


def _box(point, size, u):
    width, height = size
    return point[0] - width / 2 * u, point[1] - height * u, point[0] + width / 2 * u, point[1] + 2 * u


@pytest.mark.parametrize("country", viaje.PAISES)
def test_shown_extras_touch_neither_each_other_nor_places_nor_the_line(country):
    data, routes = routes_of(country)
    items = life_of(country)
    for route in routes:
        for direction in directions_of(data, route):
            out = v.life_on_map(data["inicio"], route, items, direction)
            project = v.map_projection(data["inicio"], route["paradas"])
            points = [project(q["lon"], q["lat"]) for q in (data["inicio"], *route["paradas"])]
            line = v.route_curve(points)
            z = v.map_zoom(data["inicio"], route["paradas"], v.CERCA_ANCHO_KM)
            big = 0 if direction == "regreso" else len(points) - 1
            for key, u in (("vida", 1.0), ("vida_cerca", 1 / z)):
                boxes = [_box(project(items[i]["lon"], items[i]["lat"]), v.DRAWING_BOXES[items[i]["dibujo"]], u)
                         for i in out.get(key, [])]
                for n, box in enumerate(boxes):
                    assert not any(v._overlap(box, other) for other in boxes[n + 1:])
                    assert not any(box[0] < x < box[2] and box[1] < y < box[3] for x, y in line)
                    for j, (x, y) in enumerate(points):
                        s = (1.15 if j == big else 0.55 if key == "vida" and v.abre_cerca(data["inicio"], route) else 0.82) * u
                        assert not v._overlap(box, (x - 27 * s, y - 7 * u - 51 * s, x + 27 * s, y - 7 * u + 2 * s)), (route["id"], key)


def test_only_long_routes_have_a_close_view_and_more_fits_in_it():
    data, routes = routes_of("camino_primitivo")
    items = life_of("camino_primitivo")
    for route in routes:
        out = v.life_on_map(data["inicio"], route, items)
        assert ("vida_cerca" in out) == (v.abre_cerca(data["inicio"], route) is not None), route["id"]
        if "vida_cerca" in out:
            assert len(out["vida_cerca"]) > len(out["vida"])


def test_the_walking_version_shares_the_map():
    for country in viaje.PAISES:
        data = viaje.cargar(country)
        items = life_of(country)
        for key in ("rutas", "grupo"):
            for run, walk in zip(data[key], data[f"{key}_caminata"]):
                assert [p.get("reaccion") for p in run["paradas"]] == [p.get("reaccion") for p in walk["paradas"]]
                assert v.life_on_map(data["inicio"], run, items) == v.life_on_map(data["inicio"], walk, items)


SITE = viaje.CARPETA.parent / "site"


@pytest.mark.skipif(not shutil.which("node"), reason="node no está")
def test_the_python_projection_is_the_one_of_the_site():
    """Same place positions, curve and zoom as site/viaje_mapa.js, run with node."""
    data = viaje.cargar("camino_primitivo")
    route = next(r for r in data["rutas"] if r["id"] == "santiago")
    payload = {"mapa": web_viaje._mapa(data), "estado": "sin_empezar", "ruta": None}
    row = web_viaje._ruta(route)
    script = f"""
const load = (file, name) => new Function(require("fs").readFileSync({json.dumps(str(SITE))} + "/" + file, "utf8") + "; return " + name + ";");
globalThis.T = (key) => key;
globalThis.MAPA_CAMARA = load("mapa_camara.js", "MAPA_CAMARA")();
globalThis.DIBUJOS = load("viaje_dibujos.js", "DIBUJOS")();
const M = load("viaje_mapa.js", "VIAJE_MAPA")();
const d = {json.dumps(payload)};
const x = {json.dumps(row)};
const svg = M.mapaSVG({{ d, rs: [x], ruta: x, km: 0, todo: false, alt: "", geo: {{}} }});
const places = [...svg.matchAll(/<circle class="v-punto" cx="([-0-9.]+)" cy="([-0-9.]+)"/g)].map((m) => [Number(m[1]), Number(m[2])]);
const line = M.camino(x, d.mapa.inicio, (lon, lat) => [lon, lat]).S;
console.log(JSON.stringify({{ places, line, zoom: M.zoomDe(d, x, 100) }}));
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    js = json.loads(out.stdout)
    project = v.map_projection(data["inicio"], route["paradas"])
    stops = [data["inicio"], *route["paradas"]]
    assert len(js["places"]) == len(stops)
    for (x, y), q in zip(js["places"], stops):
        assert (x, y) == pytest.approx(project(q["lon"], q["lat"]), abs=0.06)
    line = v.route_curve([(q["lon"], q["lat"]) for q in stops])
    assert len(line) == len(js["line"])
    for a, b in zip(js["line"], line):
        assert tuple(a) == pytest.approx(b, abs=1e-9)
    assert js["zoom"] == pytest.approx(v.map_zoom(data["inicio"], route["paradas"], 100))


def test_the_map_size_is_the_one_of_the_site():
    source = (SITE / "viaje_mapa.js").read_text(encoding="utf-8")
    assert f"const W = {v.MAP_W};" in source and f"const H = {v.MAP_H};" in source
    assert f"todo ? [48, 64, 16] : {list(v.MARGINS_ROUTE)};" in source
    assert "(todo ? 0.62 : big ? 1.15 : geo.lejos ? 0.55 : 0.82) * u" in source


def test_loader_rejects_a_yaml_that_breaks_the_rules():
    rejects(lambda d: by_drawing(d, "whaleshark").update(lon=-89.0, lat=20.0), "no está en mar")
    rejects(lambda d: by_drawing(d, "alux").update(escondites=[[-89.55, 20.22]]), "3 escondites")
    rejects(lambda d: by_drawing(d, "toh").update(dato_en=""), "dato_en")
    rejects(lambda d: by_drawing(d, "toh").update(dibujo="nothing"), "dibujo desconocido")
    rejects(lambda d: by_drawing(d, "toh").update(reaccion="nothing"), "reacción")
    rejects(lambda d: d["reacciones"].update(nowhere={"reaccion": "glow"}), "no existe")
    rejects(lambda d: d["reacciones"].update(uxmal={"reaccion": "nothing"}), "reaccion")
    rejects(lambda d: d["reacciones"].update(uxmal={"reaccion": "glow", "dato": "x"}), "van juntos")


@pytest.mark.parametrize("country", viaje.PAISES)
def test_spanish_and_english_are_complete(country):
    es, en = life_of(country), life_of(country, "en")
    assert len(es) == len(en)
    for a, b in zip(es, en):
        assert a["nombre"] and b["nombre"] and a["dato"] and b["dato"] and a["dato"] != b["dato"]
    start_es, start_en = viaje.cargar(country)["inicio"], viaje.cargar(country, "en")["inicio"]
    assert start_es["dato"] != start_en["dato"]


def test_payload_has_no_ids_and_only_the_listed_keys():
    for country in viaje.PAISES:
        for item in life_of(country):
            assert {"dibujo", "lon", "lat", "nombre", "dato", "reaccion"} <= set(item) <= {
                "dibujo", "lon", "lat", "nombre", "dato", "reaccion", "sorpresa"}
    assert [x["sorpresa"] for x in life_of() if "sorpresa" in x] == ["asteroide", "alux"]
    data = viaje.cargar("yucatan")
    life = web_viaje._life(data, DAY)
    assert life["vida_total"] == len(life["vida"]) + len(data["reacciones"])


def test_the_start_city_has_its_balloon_fact_and_the_others_keep_theirs():
    data = viaje.cargar("yucatan")
    route = data["rutas"][2]
    req = SimpleNamespace(state=SimpleNamespace(idioma="es"))
    balloons = web_viaje._datos_lugares(req, data, route, 0.0, "ida")
    assert balloons[0]["dato"] == data["inicio"]["dato"]
    assert balloons[-1]["dato"] == viaje.vestuario("yucatan")["lugares"]["chichen_itza"]["dato"]


def test_the_alux_changes_hideout_with_the_day():
    def spot(day):
        alux = next(x for x in life_of(day=day) if x["dibujo"] == "alux")
        return alux["lon"], alux["lat"]
    assert spot(DAY) == spot(DAY) == spot(DAY + timedelta(days=3))
    assert len({spot(DAY + timedelta(days=i)) for i in range(3)}) == 3


def test_the_sea_of_yucatan_has_gulls_drawn_by_the_site():
    assert viaje.cargar("yucatan")["mar"] == ["gaviota", "gaviota"]
    assert re.search(r"^    gaviota: \(\) =>", (SITE / "viaje_mapa.js").read_text(encoding="utf-8"), re.M)
