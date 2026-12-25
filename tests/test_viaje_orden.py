"""Ordered trips, B1 (docs/PLAN_VIAJES_EN_ORDEN.md): the data of Baja California, its drawings, and that nobody sees it yet.
The km live only in the yaml (the owner may change them): no test hard-codes a total, they read the yaml and check consistency."""
import copy
import re
from pathlib import Path

import pytest
import yaml

import viaje
from dashboard.etapas import stage_km
from viaje import orden

ROOT = Path(__file__).resolve().parent.parent
RAW = {zone: yaml.safe_load((ROOT / "viaje" / "orden" / f"{zone}.yaml").read_text(encoding="utf-8")) for zone in orden.TRIPS}
TRIPS = {zone: orden.load(zone) for zone in orden.TRIPS}
DRAWINGS = (ROOT / "site" / "viaje_dibujos.js").read_text(encoding="utf-8")
DRAWING_KEYS = set(re.findall(r"^    (\w+): ", DRAWINGS.split("const DIB = {", 1)[1].split("\n  };", 1)[0], re.M))
STEPS = 25
SLACK = 0.06   # degrees (about 6 km): the real road bends inland where the straight chord between two towns clips a cape


def _places(trip):
    return [trip["start"]] + [t for s in trip["stages"] for t in s["towns"]]


def _land(trip, lon, lat):
    return viaje.on_land({"agua": None, "isla": None, "costa": trip["coast"]}, lon, lat)


def _land_near(trip, lon, lat):
    return any(_land(trip, lon + dx, lat + dy) for dx in (0, SLACK, -SLACK) for dy in (0, SLACK, -SLACK))


@pytest.fixture(params=orden.TRIPS)
def trip(request):
    return TRIPS[request.param]


def test_loader_is_validated_and_cached(trip):
    assert orden.load(trip["zone"]) is trip
    assert [s["id"] for s in trip["stages"]] == orden.stage_ids(trip["zone"])
    with pytest.raises(orden.OrderedTripError):
        orden.load("no_such_trip")


def test_stages_are_chained(trip):
    begin = trip["start"]
    for stage in trip["stages"]:
        assert stage["start"] == begin
        begin = stage["towns"][-1]
        assert "start" not in RAW[trip["zone"]]["stages"][0]["towns"][0]   # derived, never repeated in the yaml


def test_towns_grow_and_end_at_the_stage_length(trip):
    for stage, raw in zip(trip["stages"], RAW[trip["zone"]]["stages"]):
        kms = [t["km"] for t in stage["towns"]]
        assert kms[0] > 0 and kms == sorted(set(kms))
        assert kms[-1] == stage["km"] == raw["km"] == raw["towns"][-1][4]


def test_the_three_derived_lengths(trip):
    for stage in trip["stages"]:
        lengths = orden.stage_lengths(stage)
        assert lengths["team"] == stage["km"]
        assert lengths["alone"] == pytest.approx(stage["km"] / 3)
        assert lengths["walking"] == pytest.approx(stage["km"] / 2)
        assert lengths["alone_walking"] == pytest.approx(stage["km"] / 6)
        assert lengths["alone"] == stage_km(stage["km"], alone=True)
        for alone in (False, True):
            for walking in (False, True):
                towns = orden.scaled_towns(stage, alone, walking)
                total = stage_km(stage["km"], alone, walking)
                assert towns[-1]["km"] == pytest.approx(total)
                assert [t["km"] / total for t in towns] == pytest.approx([t["km"] / stage["km"] for t in stage["towns"]])
    total = sum(s["km"] for s in trip["stages"])
    assert total == sum(r["km"] for r in RAW[trip["zone"]]["stages"])


def test_ids_do_not_collide_with_existing_ones(trip):
    route_ids, place_ids = set(), set()
    for country in viaje.PAISES:
        data = viaje.cargar(country)
        place_ids.add(data["inicio"]["id"])
        for source in (data, data["legado"]):
            for key in ("rutas", "grupo", "rutas_caminata", "grupo_caminata"):
                for route in source[key]:
                    route_ids.add(route["id"])
                    place_ids |= {p["id"] for p in route["paradas"]}
    stage_ids = [s["id"] for s in trip["stages"]]
    assert not set(stage_ids) & route_ids
    assert not set(stage_ids) & place_ids
    assert not any(i.endswith(viaje.SUFIJO_CAMINATA) for i in stage_ids)
    assert not {p["id"] for p in _places(trip)} & (route_ids | place_ids)
    assert not {viaje.ruta_base(i) for i in stage_ids} & route_ids
    for stage_id in stage_ids:   # B2: a stage is found as a route of its own trip, never of a zone of `PAISES`
        zone, route = viaje.buscar_ruta(stage_id)
        assert zone == trip["zone"] and route["id"] == stage_id and route["paradas"][-1]["id"] == next(
            s for s in trip["stages"] if s["id"] == stage_id)["towns"][-1]["id"]
        assert viaje.ruta_de(trip["zone"], stage_id + viaje.SUFIJO_CAMINATA)["km"] == route["km"] / 2


def test_stage_ids_fit_the_route_columns_with_the_walking_suffix(trip):
    assert all(len(s["id"] + viaje.SUFIJO_CAMINATA) <= 30 for s in trip["stages"])


def test_towns_and_the_road_are_on_land(trip):
    places = _places(trip)
    for place in places:
        assert _land(trip, place["lon"], place["lat"]), place["id"]
    for a, b in zip(places, places[1:]):   # the road between neighbours never goes out to sea
        for i in range(STEPS + 1):
            t = i / STEPS
            lon, lat = a["lon"] + (b["lon"] - a["lon"]) * t, a["lat"] + (b["lat"] - a["lat"]) * t
            assert _land_near(trip, lon, lat), (a["id"], b["id"], round(lon, 3), round(lat, 3))


def test_every_drawing_exists(trip):
    assert {p["drawing"] for p in _places(trip)} <= DRAWING_KEYS
    for stage in trip["stages"][:-1]:
        assert stage["towns"][-1]["drawing"] != "pueblo"   # each destination has its own drawing


def test_texts_in_both_languages(trip):
    for text in [trip["name"]] + [s[k] for s in trip["stages"] for k in ("name", "fact")]:
        assert set(text) == {"es", "en"} and all(text.values())
    assert all(p["name"] and p["name_en"] for p in _places(trip))
    assert all(s["fact"]["es"] != s["fact"]["en"] for s in trip["stages"])


def test_goals_and_the_last_stage_is_a_goal(trip):
    assert trip["stages"][-1]["goal"] is True
    assert [bool(r.get("goal")) for r in RAW[trip["zone"]]["stages"]] == [s["goal"] for s in trip["stages"]]
    raw = copy.deepcopy(RAW[trip["zone"]])
    raw["stages"][-1]["goal"] = False
    with pytest.raises(orden.OrderedTripError, match="goal"):
        orden.validate(raw, trip["zone"])


def test_bad_data_is_refused(trip):
    zone = trip["zone"]
    cases = {
        "growing": lambda r: r["stages"][0]["towns"][0].__setitem__(4, r["stages"][0]["km"] + 1),
        "last town": lambda r: r["stages"][0].__setitem__("km", r["stages"][0]["km"] + 1),
        "suffix": lambda r: r["stages"][0].__setitem__("id", "bc_ensenada__caminata"),
        "english": lambda r: r["stages"][0]["fact"].pop("en"),
        "repeated": lambda r: r["stages"][1].__setitem__("id", r["stages"][0]["id"]),
        "zone": lambda r: r.__setitem__("zone", "other"),
    }
    for name, damage in cases.items():
        raw = copy.deepcopy(RAW[zone])
        damage(raw)
        with pytest.raises(orden.OrderedTripError):
            orden.validate(raw, zone)


def test_nobody_sees_ordered_trips_without_the_switch():
    """B2: the registry is read only by the files of the person's ordered trip; none of the lists of zones (`PAISES`, cities, screens) has it."""
    assert not set(orden.TRIPS) & set(viaje.PAISES)
    for city in viaje.ciudades():
        assert "tijuana" not in str(city).lower()
    reading = {ROOT / "web" / name for name in ("viaje_estado.py", "viaje_etapas.py", "viaje_largo.py", "viaje.py", "viaje_llegada.py",
                                                 "mientras.py", "calculo.py", "viaje_grupo.py", "viaje_etapas_grupo.py", "viaje_lugares.py",
                                                 "premios.py", "vestuario.py", "monito.py", "app_monito.py", "viajes_en_orden.py")} | {ROOT / "viaje" / "__init__.py"}
    reading |= {ROOT / "dashboard" / "premios.py", ROOT / "dashboard" / "vestuario.py"}   # B4: what Baja gives (thresholds, clothes by number of stamps)
    reading |= {ROOT / "site" / name for name in ("bailes.js", "mascotas.js", "vestuario.js", "escenas_baja_california.js", "viaje_pasaporte.js", "viaje_orden.js")}
    reading |= {ROOT / "web" / "sitio.py", ROOT / "site" / "index.html", ROOT / "dashboard" / "validar.py"}   # the file name of its scenes; the white list
    inside = {ROOT / "viaje" / "orden", ROOT / "tests"}
    for folder in ("web", "dashboard", "site", "plan", "scripts", "viaje"):
        for path in (ROOT / folder).rglob("*"):
            if path.suffix not in (".py", ".js", ".html", ".yaml") or any(parent in inside for parent in path.parents) or path in reading:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            assert not re.search(r"(?<!sitio\.)viaje\.orden", text) and "from viaje import orden" not in text, path   # «sitio.viaje.orden.*» are texts
            assert "baja_california" not in text, path
