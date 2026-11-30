"""R4: lo que ofrece el diálogo «Repetir semanas» (`calculo._ui_saltos`): la semana pasada solo si aplica, y las anteriores con las
fechas de su última vuelta."""
from datetime import datetime, timedelta

from ayudas import crudo_con, INI
from dashboard.ajustes import normalizar_config
from web import calculo, plan_vivo

LUN = lambda i: INI + timedelta(weeks=i)   # noqa: E731


def _ui(crudo, dia, editable=True):
    cfg = normalizar_config(crudo)
    return calculo._ui_saltos(cfg, {"repetir_url": "/plan/repetir"}, datetime.combine(dia, datetime.min.time()) + timedelta(hours=15), editable)


def _saltar(crudo, plan_n, dia, x):
    plan = {"start": INI.isoformat(), "weeks": [{"n": i, "kind": "carga", "sessions": []} for i in range(1, plan_n + 1)]}
    cfg = plan_vivo.con_pausas(normalizar_config(crudo), dia)
    return (plan_vivo.repetir(crudo, plan, cfg, dia) if x is None else plan_vivo.retomar(crudo, plan, cfg, dia, x))[0]


def test_semana_pasada_y_anteriores_sin_repetidas():
    ui = _ui(crudo_con(), LUN(4) + timedelta(days=2))   # semana 5
    assert ui["repetir_pasada"] == {"semana": 4, "sigue": 5, "desde": LUN(3).isoformat(), "hasta": (LUN(3) + timedelta(days=6)).isoformat()}
    assert ui["repetir_esta"] == {"semana": 5, "sigue": 6}
    assert [o["semana"] for o in ui["retomar_opciones"]] == [1, 2, 3]   # sin la 4: ya es «la semana pasada»


def test_semana_1_no_hay_pasada_ni_anteriores():
    ui = _ui(crudo_con(), INI + timedelta(days=2))
    assert ui["repetir_pasada"] is None and ui["retomar_opciones"] == [] and ui["repetir_esta"] == {"semana": 1, "sigue": 2}


def test_en_pausa_o_sin_permiso_no_sale_nada():
    crudo = plan_vivo.agregar_evento(crudo_con(), "enfermedad", LUN(3).isoformat(), (LUN(3) + timedelta(days=6)).isoformat())
    ui = _ui(crudo, LUN(3) + timedelta(days=2))
    assert ui["repetir_pasada"] is None and ui["repetir_esta"] is None and ui["retomar_opciones"] == [] and ui["propuesta_url"] is None
    assert _ui(crudo_con(), LUN(4), editable=False)["repetir_esta"] is None


def test_pausa_en_medio_la_pasada_es_la_ultima_con_plan():
    crudo = plan_vivo.agregar_evento(crudo_con(), "enfermedad", LUN(3).isoformat(), (LUN(3) + timedelta(days=6)).isoformat())
    ui = _ui(crudo, LUN(4) + timedelta(days=2))   # semana real 5 = la 4 del plan; la real 4 fue pausa
    assert ui["repetir_esta"]["semana"] == 4
    assert ui["repetir_pasada"] == {"semana": 3, "sigue": 4, "desde": LUN(2).isoformat(), "hasta": (LUN(2) + timedelta(days=6)).isoformat()}
    assert [o["semana"] for o in ui["retomar_opciones"]] == [1, 2]


def test_ya_repetida_no_ofrece_la_pasada_y_las_fechas_son_de_la_ultima_vuelta():
    crudo = _saltar(crudo_con(), 12, LUN(2) + timedelta(days=2), None)   # en la 3, repite: la 4 real vuelve a ser la 3
    ui = _ui(crudo, LUN(3) + timedelta(days=2))   # segunda vuelta de la 3
    assert ui["repetir_pasada"] is None and ui["repetir_esta"] == {"semana": 3, "sigue": 4}
    assert [o["semana"] for o in ui["retomar_opciones"]] == [1, 2]
    ui = _ui(crudo, LUN(4) + timedelta(days=2))   # la 4: la pasada es la 3 de la última vuelta
    assert ui["repetir_pasada"]["semana"] == 3 and ui["repetir_pasada"]["desde"] == LUN(3).isoformat()
    assert [o["semana"] for o in ui["retomar_opciones"]] == [1, 2]
    crudo = _saltar(crudo, 12, LUN(4) + timedelta(days=2), 2)   # y vuelve a la 2: secuencia 1 2 3 3 2 3 4...
    ui = _ui(crudo, LUN(4) + timedelta(days=2))   # esta semana toca la 2 otra vez
    assert ui["repetir_pasada"] is None and [o["semana"] for o in ui["retomar_opciones"]] == [1]
    ui = _ui(crudo, LUN(5) + timedelta(days=2))   # la 3: la pasada es la 2 de la última vuelta
    assert ui["repetir_pasada"]["semana"] == 2 and ui["repetir_pasada"]["desde"] == LUN(4).isoformat()
    assert [o["semana"] for o in ui["retomar_opciones"]] == [1]
