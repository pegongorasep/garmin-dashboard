"""Sources F3a: phone heart-rate samples feed zones and load; hierarchy in the whole build; card gating; privacy."""
import json
from datetime import datetime

from dashboard import build, validar
from dashboard.ajustes import normalizar_config

HOY = datetime(2026, 12, 16, 9, 0)   # Wednesday
PLAN = {"start": "2026-12-14", "weeks": []}


def _crudo(**perfil):
    return {"perfil": {"zona_horaria": "America/Merida", **perfil}, "corrida": {"inicio": "2026-12-14"}, "sin_plan": True}


def _run(config, samples=True, avg=True, resting=()):
    act = {"id": "m1", "manual": True, "es_carrera": False, "startTimeLocal": "2026-12-15T12:00:00", "activityType": {"typeKey": "running"},
           "distance": 5000, "duration": 1800}
    if avg:
        act["averageHR"] = 140
    det = {"m1": {"fc_muestras": [[i * 12, 150] for i in range(150)]}} if samples else {}
    data = {"daily_summaries": [], "sleep": [], "hrv": [], "activities": [act], "details": det, "hr_zones": [], "meta": {}, "historial": None,
            "inbody": None, "resting_phone": [{"calendarDate": d, "heartRate": {"restingValue": v}} for d, v in resting]}
    return build.build(data, PLAN, {**config, "garmin_conectado": False}, HOY)


def test_birth_year_becomes_age_and_tanaka_max():
    cfg = normalizar_config(_crudo(anio_nacimiento=1996))
    assert cfg["edad"] == datetime.now().year - 1996 and cfg["max_hr"] == round(208 - 0.7 * cfg["edad"])
    assert normalizar_config(_crudo(fc_max=190))["anio_nacimiento"] is None   # absent = unknown
    assert normalizar_config(_crudo(fc_max=190, anio_nacimiento="x"))["anio_nacimiento"] is None
    assert normalizar_config(_crudo(fc_max=190))["fc_max_escrita"] is None   # 190 is the factory value, not typed
    assert normalizar_config(_crudo(fc_max=182, fc_reposo=55))["fc_reposo_escrita"] == 55


def test_phone_samples_give_zone_minutes_and_load():
    cfg = normalizar_config(_crudo(edad=30))
    out = _run(cfg)
    dist = out["detalles"]["distribucion"]
    assert sum(dist["minutos"].values()) > 29 and "sin_fc" not in dist   # 150 samples x 12 s = 30 min (last weighs 0)
    assert out["detalles"]["carga"]["run"] > 0
    assert out["ui"]["zonas_origen"] == "edad" and out["ui"]["pedir_nacimiento"] is False


def test_phone_resting_makes_karvonen():
    cfg = normalizar_config(_crudo(edad=30))
    out = _run(cfg, resting=[("2026-12-14", 60), ("2026-12-15", 62)])
    assert out["ui"]["zonas_origen"] == "calculadas"
    assert out["zonas"][0]["piso"] == round(61 + 0.5 * (187 - 61))


def test_card_gating_and_prompt():
    cfg = normalizar_config(_crudo(edad=30))
    sin = _run(cfg, samples=False, avg=False)
    assert sin["detalles"]["distribucion"]["sin_fc"] is True
    assert "sin_fc" not in _run(cfg, samples=False, avg=True)["detalles"]["distribucion"]   # fc_prom alone counts as HR data
    sin_edad = _run(normalizar_config(_crudo()) if False else normalizar_config(_crudo(fc_max=190)))
    assert sin_edad["ui"]["pedir_nacimiento"] is True   # no age and no typed max


def test_samples_and_birth_year_never_reach_data_json():
    cfg = normalizar_config(_crudo(anio_nacimiento=1990))
    out = _run(cfg)
    assert validar.problemas(out) == []
    texto = json.dumps(out)
    assert "fc_muestras" not in texto and "1990" not in texto and "anio_nacimiento" not in texto
    out["detalles"]["fc_muestras"] = [[0, 100]]
    assert any("fc_muestras" in p for p in validar.problemas(out))
