"""Sim6 F2 item 3: «Tu más larga»: the run (or walk, separately) of today is the longest ever and there were at least 3 before (`hoy.mas_larga`)."""
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from ayudas import CONFIG_FIXTURE, fixture
from dashboard import build
from test_build import _act

ROOT = Path(__file__).parent.parent
PLAN = ROOT / "plan" / "plan.example.json"


def salida(dia_hoy: str, actividades: list, config=CONFIG_FIXTURE):
    hoy = date.fromisoformat(dia_hoy)
    return build.build({**fixture(), "activities": actividades}, build.load(PLAN), config,
                       datetime(hoy.year, hoy.month, hoy.day, 20, 0, tzinfo=ZoneInfo("America/Merida")))


def act(i: int, dia: str, km: float, tipo="running"):
    return _act(i, dia, tipo, minutos=40, distance=km * 1000.0)


PREVIAS = [act(1, "2026-11-10", 5.0), act(2, "2026-11-14", 7.9), act(3, "2026-11-20", 6.0)]


def test_longest_run_ever_with_three_before_is_told():
    out = salida("2026-12-02", [*PREVIAS, act(9, "2026-12-02", 8.2)])
    assert out["hoy"]["mas_larga"] == [{"tipo": "corrida", "km": 8.2}]


def test_needs_three_before_and_to_beat_all_of_them():
    assert "mas_larga" not in salida("2026-12-02", [*PREVIAS[:2], act(9, "2026-12-02", 8.2)])["hoy"]
    assert "mas_larga" not in salida("2026-12-02", [*PREVIAS, act(9, "2026-12-02", 7.9)])["hoy"]
    assert "mas_larga" not in salida("2026-12-02", [*PREVIAS, act(9, "2026-12-01", 8.2)])["hoy"]   # yesterday's is not «just logged»


def test_walks_are_told_apart_from_runs():
    caminatas = [act(20 + n, f"2026-11-{10 + n:02d}", 2.0 + n, "walking") for n in range(3)]
    out = salida("2026-12-02", [*PREVIAS, *caminatas, act(9, "2026-12-02", 3.0), act(10, "2026-12-02", 9.5, "walking")])
    assert out["hoy"]["mas_larga"] == [{"tipo": "caminata", "km": 9.5}]   # the 3 km run is not a record: the walk is, separately


def test_the_week_card_marks_the_record_with_one_run_too():
    lunes = salida("2026-11-30", [*PREVIAS[:2], act(3, "2026-11-12", 6.0), act(9, "2026-11-25", 8.2)])
    assert lunes["hoy"]["tu_semana"]["destacado"] == {"tipo": "larga", "km": 8.2, "record": True}
    sin_record = salida("2026-11-30", [*PREVIAS, act(9, "2026-11-25", 7.0), act(10, "2026-11-26", 6.5)])
    assert sin_record["hoy"]["tu_semana"]["destacado"] == {"tipo": "larga", "km": 7.0}


def test_the_festejo_of_the_session_done_today_carries_it():
    from dashboard.celebraciones import celebraciones
    semanas = [{"inicio": "2026-11-30", "sesiones": [{"id": "x", "name": "Fácil 1", "estado": "hecha", "fecha": "2026-12-02", "minutos": 40},
                                                    {"id": "y", "name": "Fácil 2", "estado": "hecha", "fecha": "2026-12-01", "minutos": 30}]}]
    lista = celebraciones(date(2026, 12, 2), semanas, mas_larga=[{"tipo": "corrida", "km": 8.2}])["hoy"]
    por_fecha = {x["fecha"]: x for x in lista if x["tipo"] == "sesion"}
    assert por_fecha["2026-12-02"]["mas_larga"] == {"tipo": "corrida", "km": 8.2}
    assert "mas_larga" not in por_fecha["2026-12-01"]
    assert all("mas_larga" not in x for x in celebraciones(date(2026, 12, 2), semanas)["hoy"])
