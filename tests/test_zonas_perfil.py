"""Zonas elegidas por la persona (Aprende Z1): validar, calcular, normalizar la config y elegir en el build."""
import json
from pathlib import Path

import pytest

from ayudas import AHORA, CONFIG_FIXTURE
from dashboard import ajustes, build
from dashboard.metricas import zonas as m_zonas
from test_zonas_garmin import PROPIO, _data

ROOT = Path(__file__).parent.parent
MANUAL = {"metodo": "manual", "fc_max": 190, "pisos": [110, 130, 145, 160, 175]}
RESERVA = {"metodo": "reserva", "fc_max": 190, "fc_reposo": 60}


def test_validar_zonas():
    assert m_zonas.validar_zonas({"metodo": "edad", "edad": 40}) == {}
    assert m_zonas.validar_zonas({"metodo": "edad", "edad": 9}) == {"edad": "edad"}
    assert m_zonas.validar_zonas({"metodo": "edad", "edad": "40"}) == {"edad": "edad"}
    assert m_zonas.validar_zonas({"metodo": "xx"}) == {"metodo": "metodo"} and m_zonas.validar_zonas(None) == {"metodo": "metodo"}
    assert m_zonas.validar_zonas({"metodo": "reserva", "fc_max": 119, "fc_reposo": 60}) == {"fc_max": "fc_max"}
    assert m_zonas.validar_zonas({"metodo": "reserva", "fc_max": 190, "fc_reposo": 29}) == {"fc_reposo": "fc_reposo"}
    assert m_zonas.validar_zonas({**MANUAL}) == {}
    assert m_zonas.validar_zonas({**MANUAL, "pisos": [110, 130]}) == {"pisos": "pisos"}
    assert m_zonas.validar_zonas({**MANUAL, "pisos": [110, 130, 130, 160, 175]}) == {"pisos": "pisos_orden"}
    assert m_zonas.validar_zonas({**MANUAL, "pisos": [110, 130, 145, 160, 190]}) == {"pisos": "pisos_max"}
    assert m_zonas.validar_zonas({**MANUAL, "fc_max": 231}) == {"fc_max": "fc_max"}


def test_zonas_de_perfil():
    z = m_zonas.zonas_de_perfil({"metodo": "edad"}, 40)   # máxima 180
    assert z[0] == ("Z1", 90, 108) and z[4] == ("Z5", 162, 180)
    z = m_zonas.zonas_de_perfil(RESERVA, None)
    assert z == m_zonas.zones(190, 60, [50, 60, 70, 80, 90]) and z[0][1] == 125
    z = m_zonas.zonas_de_perfil(MANUAL)
    assert z[0] == ("Z1", 110, 130) and z[4] == ("Z5", 175, 190)
    assert m_zonas.zonas_de_perfil({"metodo": "edad"}, None) is None and m_zonas.zonas_de_perfil(None) is None


def _crudo(**perfil):
    return {"perfil": {"zona_horaria": "America/Merida", "edad": 40, **perfil}, "corrida": {"inicio": "2026-11-30"}}


def test_config_vieja_y_rara_caen_al_default():
    assert ajustes.normalizar_config(_crudo())["zonas_perfil"] is None
    for raro in ("hola", 5, {"metodo": "inventado"}, {"metodo": "reserva", "fc_max": "x"}, {"metodo": "manual", "pisos": [1, 2]}):
        c = ajustes.normalizar_config(_crudo(zonas=raro))
        assert c["zonas_perfil"] is None and c["max_hr"] == 180


def test_config_valida_y_fc_max_coherente():
    c = ajustes.normalizar_config(_crudo(zonas=MANUAL))
    assert c["zonas_perfil"] == {"metodo": "manual", "fc_max": 190, "fc_reposo": None, "pisos": MANUAL["pisos"]} and c["max_hr"] == 190
    c = ajustes.normalizar_config(_crudo(zonas=RESERVA, fc_max=170))
    assert c["max_hr"] == 190
    c = ajustes.normalizar_config(_crudo(zonas={"metodo": "edad"}, fc_max=170))
    assert c["max_hr"] == 180 and c["zonas_perfil"]["metodo"] == "edad"


def _build(config, hr=()):
    plan = build.load(ROOT / "plan" / "plan.example.json")
    return build.build(_data(list(hr)), plan, config, AHORA)


@pytest.mark.parametrize("zp,origen", [(MANUAL, "manual"), (RESERVA, "reserva"), ({"metodo": "edad", "fc_max": None, "fc_reposo": None, "pisos": None}, "edad")])
def test_build_elige_el_perfil_sin_garmin(zp, origen):
    out = _build({**CONFIG_FIXTURE, "edad": 40, "zonas_perfil": zp})
    assert out["ui"]["zonas_origen"] == origen and len(out["zonas"]) == 5
    esperado = m_zonas.zonas_de_perfil(zp, 40)
    assert [(z["piso"], z["techo"]) for z in out["zonas"]] == [(a, b) for _, a, b in esperado]


def test_garmin_gana_al_perfil():
    out = _build({**CONFIG_FIXTURE, "zonas_perfil": MANUAL}, [PROPIO])
    assert out["ui"]["zonas_origen"] == "garmin" and out["zonas"][0]["piso"] == 118


def test_lpm_en_el_plan_solo_con_reserva_o_manual():
    def lpm(zp):
        return json.dumps(_build({**CONFIG_FIXTURE, "edad": 40, "zonas_perfil": zp})["plan"])
    assert '"lpm": [' in lpm(MANUAL) and '"lpm": [' in lpm(RESERVA)
    assert '"lpm": [' not in lpm({"metodo": "edad"})


def test_sin_garmin_conectado_y_con_edad_pasa_a_edad():
    out = _build({**CONFIG_FIXTURE, "edad": 40, "fc_max_escrita": None, "garmin_conectado": False})   # no typed max: Tanaka (40 -> 180)
    assert out["ui"]["zonas_origen"] == "edad" and out["zonas"][0]["piso"] == 90
    out = _build({**CONFIG_FIXTURE, "edad": None, "garmin_conectado": False})
    assert out["ui"]["zonas_origen"] == "calculadas"
    out = _build({**CONFIG_FIXTURE, "edad": 40})   # sin la clave garmin_conectado: como hoy
    assert out["ui"]["zonas_origen"] == "calculadas"
