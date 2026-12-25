"""The banner of an open pause (`ui.pausa`): Python writes the texts, the site only paints them and posts «Ya estoy bien»."""
from datetime import timedelta

import pytest

from ayudas import INI, crudo_con
from dashboard.ajustes import normalizar_config
from web import calculo, plan_vivo

HOY = INI + timedelta(days=2)   # a Wednesday; the pause starts on Monday INI


def _cfg(crudo):
    return plan_vivo.con_pausas(normalizar_config(crudo), HOY)


def _abierta(base=None):
    return plan_vivo.agregar_evento(base or crudo_con(), "lesion", INI.isoformat(), None)


def test_no_banner_without_an_open_pause():
    assert calculo._ui_pausa(_cfg(crudo_con()), HOY, "", True, "es") is None
    cerrada = plan_vivo.agregar_evento(crudo_con(), "lesion", INI.isoformat(), (INI + timedelta(days=1)).isoformat())
    assert calculo._ui_pausa(_cfg(cerrada), HOY, "", True, "es") is None


def test_banner_names_the_day_and_one_tap_closes_it():
    cfg = _cfg(_abierta())
    p = calculo._ui_pausa(cfg, HOY, "", True, "es")
    (e,) = cfg["eventos"]
    assert p["titulo"] == "Plan en pausa desde el lunes 9"
    assert p["boton"] == "Ya estoy bien" and p["url"] == f"/plan/evento/{e['id']}/cerrar"
    assert p["confirma"] == "Tu plan sigue desde esta semana."


def test_the_confirmation_says_the_race_does_not_move():
    base = crudo_con({"metas": [{"id": "r1", "tipo": "carrera", "fecha": "2027-04-18", "distancia_km": 10, "nombre": "10K", "en_plan": True}]})
    p = calculo._ui_pausa(_cfg(_abierta(base)), HOY, "", True, "es")
    assert p["confirma"] == "Tu plan sigue desde esta semana. La carrera del 18 de abril no se mueve."
    assert calculo._ui_pausa(_cfg(_abierta(base)), HOY, "", True, "en")["confirma"].endswith("The race on April 18 stays where it is.")


@pytest.mark.parametrize("pref,editable,url", [("/a/7", True, "/a/7/plan/evento/{id}/cerrar"), ("/a/7", False, None)])
def test_a_coach_view_keeps_the_prefix_and_a_viewer_gets_no_button(pref, editable, url):
    cfg = _cfg(_abierta())
    p = calculo._ui_pausa(cfg, HOY, pref, editable, "es")
    assert p["url"] == (url.format(id=cfg["eventos"][0]["id"]) if url else None) and p["titulo"].startswith("Plan en pausa")


def test_validar_only_accepts_the_own_close_route():
    from dashboard import validar
    ok = {"titulo": "a", "boton": "b", "confirma": "c", "url": "/plan/evento/e1/cerrar"}
    assert validar.problemas({"ui": {"pausa": ok}}) == [p for p in validar.problemas({"ui": {}})]
    assert "ui.pausa no vale" in validar.problemas({"ui": {"pausa": {**ok, "url": "https://evil.example/x"}}})


# --- Sim6 B4: coming back from an injury pause of a week or more (the engine has no reduced return week: a note only) ---

def _cerrada(dias_de_pausa, tipo="lesion"):
    hasta = INI + timedelta(days=dias_de_pausa)
    return plan_vivo.agregar_evento(crudo_con(), tipo, INI.isoformat(), hasta.isoformat()), hasta


def test_resuming_from_a_long_injury_pause_says_to_take_it_easy_for_seven_days():
    crudo, hasta = _cerrada(14)
    for dia in range(7):
        cfg = plan_vivo.con_pausas(normalizar_config(crudo), hasta + timedelta(days=dia))
        assert "versión suave" in calculo._ui_regreso(cfg, hasta + timedelta(days=dia), "es")
    cfg = plan_vivo.con_pausas(normalizar_config(crudo), hasta + timedelta(days=7))
    assert calculo._ui_regreso(cfg, hasta + timedelta(days=7), "es") is None
    assert "easy version" in calculo._ui_regreso(plan_vivo.con_pausas(normalizar_config(crudo), hasta), hasta, "en")


def test_no_return_note_for_a_short_pause_an_illness_or_an_open_pause():
    for crudo, hasta in (_cerrada(3), _cerrada(14, "enfermedad")):
        cfg = plan_vivo.con_pausas(normalizar_config(crudo), hasta)
        assert calculo._ui_regreso(cfg, hasta, "es") is None
    assert calculo._ui_regreso(_cfg(_abierta()), HOY, "es") is None


def test_the_close_confirmation_of_a_long_injury_carries_the_return_note():
    hoy = INI + timedelta(days=14)
    cfg = plan_vivo.con_pausas(normalizar_config(_abierta()), hoy)
    assert "versión suave" in calculo._ui_pausa(cfg, hoy, "", True, "es")["confirma"]
    assert "versión suave" not in calculo._ui_pausa(_cfg(_abierta()), HOY, "", True, "es")["confirma"]   # 2 days: nothing to ramp
