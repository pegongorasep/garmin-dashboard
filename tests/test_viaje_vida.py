"""Map life (docs/PLAN_MAPA.md M4): the `vida` of a country's yaml, its validation and what the screen gets."""
import copy
from datetime import date, timedelta

import pytest
import yaml

import viaje

RAW = yaml.safe_load((viaje.CARPETA / "yucatan.yaml").read_text(encoding="utf-8"))


def life_of(country="yucatan", lang="es", day=date(2026, 12, 21)):
    return viaje.vida_del_dia(viaje.cargar(country, lang), day)


def rejects(change, message):
    raw = copy.deepcopy(RAW)
    change(raw["vida"])
    with pytest.raises(viaje.ViajeError, match=message):
        viaje.validar(raw, "yucatan")


def by_drawing(items, drawing):
    return next(x for x in items if x["dibujo"] == drawing)


def test_items_per_level_and_unique_drawings():
    items = life_of()
    levels = [x["nivel"] for x in items]
    assert levels.count(1) <= 8 and levels.count(2) <= 13 and len(items) == 35
    assert len({x["dibujo"] for x in items}) == len(items)


def test_every_thing_is_on_land_or_sea_as_declared_and_spaced():
    country = viaje.cargar("yucatan")
    places = [(p["lon"], p["lat"]) for r in country["rutas"] + country["grupo"] for p in r["paradas"]]
    for i, item in enumerate(country["vida"]):
        for point in item["puntos"]:
            if "sobre" not in item:
                assert viaje.on_land(country, *point) == (item["en"] == "tierra"), item["dibujo"]
                assert min(viaje.km_between(point, p) for p in places) >= viaje.LIFE_MIN_KM[item["nivel"]], item["dibujo"]
            for other in country["vida"][:i]:
                gap = viaje.LIFE_MIN_KM[max(item["nivel"], other["nivel"])]
                assert min(viaje.km_between(point, x) for x in other["puntos"]) >= gap, (item["dibujo"], other["dibujo"])


def test_loader_rejects_a_yaml_that_breaks_the_rules():
    rejects(lambda v: by_drawing(v, "jaguar").update(lugar=[-90.30, 20.82]), "km de «flamingos»")
    rejects(lambda v: by_drawing(v, "ceiba").update(lugar=[-89.62, 20.90]), "del lugar «merida»")
    rejects(lambda v: by_drawing(v, "boat").update(lugar=[-89.0, 20.0]), "no está en mar")
    rejects(lambda v: by_drawing(v, "merida").update(sobre="nowhere"), "no existe")
    rejects(lambda v: by_drawing(v, "alux").update(escondites=[[-89.55, 20.22]]), "3 escondites")
    rejects(lambda v: by_drawing(v, "toh").update(dato_en=""), "dato_en")
    rejects(lambda v: by_drawing(v, "toh").update(nivel=4), "nivel")


def test_spanish_and_english_are_complete():
    es, en = life_of(), life_of(lang="en")
    assert len(es) == len(en)
    for a, b in zip(es, en):
        assert a["nombre"] and b["nombre"] and a["dato"] and b["dato"] and a["dato"] != b["dato"]


def test_payload_has_no_ids_and_only_the_listed_keys():
    for item in life_of():
        assert {"dibujo", "lon", "lat", "nivel", "nombre", "dato"} <= set(item) <= {
            "dibujo", "lon", "lat", "nivel", "nombre", "dato", "reaccion", "sorpresa", "sobre"}
    items = life_of()
    assert [x["sorpresa"] for x in items if "sorpresa" in x] == ["asteroide", "alux"]
    pyramid = by_drawing(items, "kukulkan")
    assert pyramid["sobre"] is True and (pyramid["lon"], pyramid["lat"]) == (-88.57, 20.68)


def test_the_alux_changes_hideout_with_the_day():
    day = date(2026, 12, 21)
    spot = lambda d: (by_drawing(life_of(day=d), "alux")["lon"], by_drawing(life_of(day=d), "alux")["lat"])
    assert spot(day) == spot(day) == spot(day + timedelta(days=3))
    assert len({spot(day + timedelta(days=i)) for i in range(3)}) == 3


def test_a_country_without_life_stays_as_before():
    for country in ("holanda", "camino_primitivo"):
        assert "vida" not in viaje.cargar(country) and life_of(country) == []


def test_yucatan_sea_has_gulls_drawn_by_the_site_and_no_random_flamingos_or_boats():
    assert viaje.cargar("yucatan")["mar"] == ["gaviota", "gaviota"]
    assert "    gaviota: () =>" in (viaje.CARPETA.parent / "site" / "viaje_mapa.js").read_text(encoding="utf-8")
