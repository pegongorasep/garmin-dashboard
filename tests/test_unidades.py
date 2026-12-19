import pytest

from dashboard import unidades as u


def test_distance_and_rounding():
    assert u.distance(10, "km") == 10
    assert u.distance(5, "mi") == 3.1
    assert u.distance(42.195, "mi", 2) == 26.22
    assert u.distance(10, "xx") == 10


def test_pace_seconds_per_unit():
    assert u.pace(300, "km") == 300
    assert u.pace(300, "mi") == pytest.approx(482.8, abs=0.1)


def test_to_meters_round_trip():
    assert round(u.to_meters(3.1, "mi")) == 4989
    assert u.to_meters(5, "km") == 5000
    assert u.distance(u.to_meters(3.1, "mi") / 1000, "mi") == 3.1


def test_label_and_normalize():
    assert u.label("mi") == "mi" and u.label(None) == "km" and u.normalize("MI ") == "mi"


@pytest.mark.parametrize("header,expected", [
    ("en-US,en;q=0.9", "mi"), ("es-MX,es;q=0.9", "km"), ("en", "km"), ("en-GB", "km"),
    ("en_US", "mi"), ("en-LR", "mi"), ("my-MM", "mi"), ("", "km"), (None, "km"), ("zh-Hans-US", "mi"),
])
def test_unit_from_locale(header, expected):
    assert u.unit_from_locale(header) == expected


def test_ui_distancia_in_data_json():
    from dashboard import ajustes
    from dashboard.construir import ui
    cfg = ajustes.config_por_defecto()
    plan = {"weeks": []}
    assert ui.build_ui(cfg, plan, [])["distancia"] == "km"
    assert ui.build_ui({**cfg, "unidades": "mi"}, plan, [])["distancia"] == "mi"
    cfg.pop("unidades", None)   # old configs without the key
    assert ui.build_ui(cfg, plan, [])["distancia"] == "km"
