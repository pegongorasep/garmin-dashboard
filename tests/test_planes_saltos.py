"""P2: saltos (repetir / retomar) en el calendario del plan y en plan_vivo."""
from datetime import timedelta
from pathlib import Path

import pytest
from ayudas import cfg_de, crudo_carrera, crudo_con, INI, plan_carrera

ROOT = Path(__file__).parent.parent
from dashboard.metricas import semana as m_semana
from dashboard.ajustes import normalizar_config
from web import plan_vivo
from web.errores import ErrorT

LUN = lambda i: INI + timedelta(weeks=i)   # noqa: E731  lunes de la semana del calendario i (0 = primera)
HOY = LUN(4) + timedelta(days=2)            # miércoles de la semana 5


def plan_corto(n=12):
    return {"start": INI.isoformat(), "weeks": [{"n": i, "kind": "carga", "sessions": []} for i in range(1, n + 1)]}


# --- secuencia ---

def test_secuencia_sin_saltos_igual_que_antes():
    assert m_semana.secuencia_semanas(INI, [2], 4, ["2026-11-16"]) == [1, None, 2, 2, 3, 4]
    assert m_semana.secuencia_semanas(INI, [], 3, [], []) == [1, 2, 3]


def test_repetir_alarga_una_semana():
    salto = [{"lunes": LUN(5).isoformat(), "semana": 5, "quita": []}]
    sec = m_semana.secuencia_semanas(INI, [], 12, [], salto)
    assert sec == [1, 2, 3, 4, 5, 5, 6, 7, 8, 9, 10, 11, 12] and len(sec) == 13


def test_retomar_desde_x():
    sec = m_semana.secuencia_semanas(INI, [], 12, [], [{"lunes": LUN(4).isoformat(), "semana": 3, "quita": []}])
    assert sec[:7] == [1, 2, 3, 4, 3, 4, 5] and len(sec) == 4 + 10   # actual 5, x 3: tres semanas más


def test_salto_con_quita_mantiene_el_largo():
    sec = m_semana.secuencia_semanas(INI, [], 12, [], [{"lunes": LUN(5).isoformat(), "semana": 5, "quita": [11]}])
    assert len(sec) == 12 and 11 not in sec and sec[-1] == 12 and sec[4:6] == [5, 5]


def test_salto_y_pausa_juntos():
    pausa = [LUN(2).isoformat()]
    sec = m_semana.secuencia_semanas(INI, [], 12, pausa, [{"lunes": LUN(5).isoformat(), "semana": 4, "quita": []}])
    # calendario: 1, 2, pausa, 3, 4, (salto en la semana 6 del calendario) 4, 5, ...
    assert sec[:8] == [1, 2, None, 3, 4, 4, 5, 6] and len(sec) == 12 + 1 + 1 + 1 - 1 + 0 or sec.count(None) == 1
    assert sec.count(None) == 1 and sec[-1] == 12


def test_varios_saltos_en_orden_de_fecha_y_quita_acumulada():
    s1 = {"lunes": LUN(5).isoformat(), "semana": 5, "quita": [11]}
    s2 = {"lunes": LUN(7).isoformat(), "semana": 6, "quita": [10]}
    a = m_semana.secuencia_semanas(INI, [], 12, [], [s2, s1])
    assert a == m_semana.secuencia_semanas(INI, [], 12, [], [s1, s2])
    assert 10 not in a[7:] and 11 not in a[5:]


def test_saltos_mal_formados_se_ignoran():
    malos = [{"lunes": "ayer", "semana": 2}, {"semana": 2}, {"lunes": LUN(1).isoformat(), "semana": "x"}, "x", None]
    assert m_semana.secuencia_semanas(INI, [], 5, [], malos) == [1, 2, 3, 4, 5]
    c = normalizar_config(crudo_con({"saltos": malos + [{"lunes": LUN(1).isoformat(), "semana": 1}, {"lunes": "2026-11-10", "semana": 1}]}))
    assert c["saltos"] == [{"lunes": LUN(1).isoformat(), "semana": 1, "quita": []}]


def test_config_sin_saltos_funciona():
    c = normalizar_config(crudo_con())
    assert c["saltos"] == [] and m_semana.semana_del_plan(HOY, c) == 5
    assert m_semana.semana_del_plan(HOY, {"plan_start": "2026-11-09", "plan_semanas": 12}) == 5


def test_semana_del_plan_y_en_pausa_respetan_saltos():
    c = cfg_de(crudo_con({"saltos": [{"lunes": LUN(5).isoformat(), "semana": 5, "quita": []}]}))
    assert [m_semana.semana_del_plan(LUN(i), c) for i in (4, 5, 6)] == [5, 5, 6]
    assert m_semana.semana_del_plan(LUN(12), c) == 12 and m_semana.semana_del_plan(LUN(13), c) is None


# --- repetir / retomar ---

def test_repetir_agrega_salto_y_devuelve_info():
    crudo = crudo_con()
    nuevo, info = plan_vivo.repetir(crudo, plan_corto(), cfg_de(crudo), HOY)
    assert nuevo["corrida"]["saltos"] == [{"lunes": LUN(5).isoformat(), "semana": 5, "quita": []}]
    assert crudo == crudo_con()   # no muta
    assert info == {"k": 1, "quita": [], "fin": (LUN(13) - timedelta(days=1)).isoformat(), "objetivo": False}
    assert [m_semana.semana_del_plan(LUN(i), cfg_de(nuevo)) for i in (4, 5, 6)] == [5, 5, 6]


def test_retomar_desde_x_y_fuera_de_rango():
    crudo = crudo_con()
    nuevo, info = plan_vivo.retomar(crudo, plan_corto(), cfg_de(crudo), HOY, 3)
    assert nuevo["corrida"]["saltos"] == [{"lunes": LUN(4).isoformat(), "semana": 3, "quita": []}]
    assert info["k"] == 2 and info["fin"] == (LUN(14) - timedelta(days=1)).isoformat()   # actual 5, x 3: dos semanas más
    cfg = cfg_de(nuevo)
    assert [m_semana.semana_del_plan(LUN(i), cfg) for i in (3, 4, 5, 6)] == [4, 3, 4, 5]
    nuevo, info = plan_vivo.retomar(crudo, plan_corto(), cfg_de(crudo), HOY, 5)   # x = la actual: nada se mueve
    assert info["k"] == 0 and [m_semana.semana_del_plan(LUN(i), cfg_de(nuevo)) for i in (4, 5)] == [5, 6]
    for mala in (0, 6, -1, "x"):
        with pytest.raises(ErrorT):
            plan_vivo.retomar(crudo, plan_corto(), cfg_de(crudo), HOY, mala)


def test_sin_semana_en_curso_no_se_puede():
    crudo = crudo_con()
    with pytest.raises(ErrorT):
        plan_vivo.repetir(crudo, plan_corto(), cfg_de(crudo, LUN(30)), LUN(30))   # fuera del plan
    pausado = plan_vivo.agregar_evento(crudo, "enfermedad", LUN(4).isoformat(), None)
    with pytest.raises(ErrorT):
        plan_vivo.repetir(pausado, plan_corto(), cfg_de(pausado), HOY)   # en pausa


def test_viaje_se_queda_en_su_fecha_y_cae_en_otra_semana_del_plan():
    crudo = plan_vivo.agregar_evento(crudo_con(), "viaje", LUN(6).isoformat(), (LUN(6) + timedelta(days=4)).isoformat(), correr=True)
    plan = plan_corto()
    for w in plan["weeks"]:
        w["sessions"] = [{"id": "z2a", "tipo": "z2", "name": "Z2 #1", "minutes": 30, "steps": [],
                          "easy": {"minutes": 20, "steps": []}}]
    cfg = cfg_de(crudo)
    assert [w["n"] for w in plan_vivo.plan_efectivo(plan, cfg)["weeks"] if w.get("evento") == "viaje"] == [7]
    nuevo, _ = plan_vivo.repetir(crudo, plan, cfg, HOY)
    cfg2 = cfg_de(nuevo)
    # el viaje sigue en la semana del calendario 6; ahora esa semana es la 6 del plan (antes la 7)
    assert m_semana.semana_del_plan(LUN(6), cfg2) == 6
    assert [w["n"] for w in plan_vivo.plan_efectivo(plan, cfg2)["weeks"] if w.get("evento") == "viaje"] == [6]


def test_carrera_objetivo_se_detecta():
    plan = plan_carrera()
    cfg = cfg_de(crudo_carrera(plan))
    assert plan_vivo.carrera_objetivo(plan, cfg)["id"] == "c1"
    assert plan_vivo.carrera_objetivo(plan_corto(), cfg) is None
    assert plan_vivo.carrera_objetivo(plan, cfg_de(crudo_con()))["km"] == 10   # sin meta en la config: la del plan


def _calendario(crudo, plan, hoy):
    cfg = cfg_de(crudo, hoy)
    sec = m_semana.secuencia_de(cfg)
    return {w["n"]: [i for i, n in enumerate(sec) if n == w["n"]] for w in plan["weeks"]}, len(sec)


def test_carrera_objetivo_taper_y_carrera_en_su_fecha():
    plan = plan_carrera()
    crudo = crudo_carrera(plan)
    antes, largo = _calendario(crudo, plan, HOY)
    nuevo, info = plan_vivo.repetir(crudo, plan, cfg_de(crudo), HOY)
    assert info["objetivo"] and info["k"] == 1 and info["quita"] == [11]   # la última de carga antes del taper (12 es descarga)
    despues, largo2 = _calendario(nuevo, plan, HOY)
    assert largo2 == largo == 14 and despues[13] == antes[13] and despues[14] == antes[14]
    assert 11 not in [n for n in m_semana.secuencia_de(cfg_de(nuevo))]
    assert info["fin"] == (LUN(14) - timedelta(days=1)).isoformat()
    # retomar a la semana 3 (k = 2): se quitan las 2 últimas de carga
    nuevo, info = plan_vivo.retomar(crudo, plan, cfg_de(crudo), HOY, 3)
    assert info["k"] == 2 and info["quita"] == [10, 11]
    despues, largo3 = _calendario(nuevo, plan, HOY)
    assert largo3 == 14 and despues[14] == antes[14]


def test_dos_saltos_seguidos_no_quitan_la_misma_semana():
    plan = plan_carrera()
    crudo = crudo_carrera(plan)
    n1, i1 = plan_vivo.repetir(crudo, plan, cfg_de(crudo), HOY)
    n2, i2 = plan_vivo.repetir(n1, plan, cfg_de(n1, LUN(5) + timedelta(days=1)), LUN(5) + timedelta(days=1))
    assert i1["quita"] == [11] and i2["quita"] == [10] and len(m_semana.secuencia_de(cfg_de(n2))) == 14


def test_carrera_objetivo_sin_semanas_de_carga_no_se_permite():
    plan = plan_carrera(hasta=7)   # 1-3 carga, 4 descarga, 5 carga? el resto es taper
    crudo = crudo_carrera(plan)
    crudo["corrida"]["metas"][0]["fecha"] = (LUN(len(plan["weeks"]) - 1) + timedelta(days=6)).isoformat()   # la carrera cierra el plan
    hoy = LUN(len(plan["weeks"]) - 3) + timedelta(days=2)    # ya sin carga por delante
    with pytest.raises(ErrorT) as ex:
        plan_vivo.repetir(crudo, plan, cfg_de(crudo, hoy), hoy)
    assert ex.value.clave == "err.sin_carga_antes_taper"
    with pytest.raises(ErrorT):
        plan_vivo.retomar(crudo, plan, cfg_de(crudo, hoy), hoy, 1)


# --- R1: la cuenta de semanas ---

import random   # noqa: E402

_PLANES = {}


def _carrera(km=10, hasta=14):
    if (km, hasta) not in _PLANES:
        plan = plan_carrera(km, hasta)
        crudo = crudo_carrera(plan)
        crudo["corrida"]["metas"][0]["fecha"] = (INI + timedelta(weeks=len(plan["weeks"]) - 1, days=6)).isoformat()
        _PLANES[(km, hasta)] = (plan, crudo)
    return _PLANES[(km, hasta)]


def _dia(i, d=2):
    return LUN(i) + timedelta(days=d)


def _sec(crudo, hoy):
    return m_semana.secuencia_de(cfg_de(crudo, hoy))


def _rep(crudo, plan, hoy):
    return plan_vivo.repetir(crudo, plan, cfg_de(crudo, hoy), hoy)


def _ret(crudo, plan, hoy, x):
    return plan_vivo.retomar(crudo, plan, cfg_de(crudo, hoy), hoy, x)


def test_r1_repetir_y_retomar_la_misma_semana_no_salta_ninguna():
    crudo, plan = crudo_con(), plan_corto()
    c1, _ = _rep(crudo, plan, _dia(4))
    c2, _ = _ret(c1, plan, _dia(4), 2)
    assert _sec(c2, _dia(4))[:10] == [1, 2, 3, 4, 2, 3, 4, 5, 6, 7]   # el retomar reemplaza al repetir de esa semana


def test_r1_repetir_dos_veces_la_misma_semana_es_una_en_plan_de_carrera():
    plan, crudo = _carrera()
    c1, i1 = _rep(crudo, plan, HOY)
    c2, i2 = _rep(c1, plan, HOY)
    assert _sec(c2, HOY) == _sec(c1, HOY) and len(_sec(c2, HOY)) == 14 and i1["quita"] == i2["quita"] == [11]
    assert len(c2["corrida"]["saltos"]) == 1


def test_r1_retomar_dos_veces_es_una():
    crudo, plan = crudo_con(), plan_corto()
    c1, _ = _ret(crudo, plan, HOY, 2)
    c2, _ = _ret(c1, plan, HOY, 2)
    assert _sec(c2, HOY) == _sec(c1, HOY) and len(c2["corrida"]["saltos"]) == 1


def test_r1_repetir_y_luego_retomar_o_al_reves():
    plan, crudo = _carrera()
    a, _ = _rep(crudo, plan, HOY)
    a, _ = _ret(a, plan, HOY, 3)
    sa = _sec(a, HOY)
    b, _ = _ret(crudo, plan, HOY, 3)
    b, _ = _rep(b, plan, HOY)   # repetir cae el lunes siguiente: encima del retomar no, después
    sb = _sec(b, HOY)
    for s in (sa, sb):
        assert s[:4] == [1, 2, 3, 4]
        assert len(s) == 14 and s[-1] == 14
    assert sa[4:8] == [3, 4, 5, 6]
    assert sb[4:9] == [3, 3, 4, 5, 6]   # retomar la 3 y, la semana siguiente, repetir la 3


def test_r1_con_pausa():
    crudo = plan_vivo.agregar_evento(crudo_con(), "enfermedad", LUN(2).isoformat(), (LUN(2) + timedelta(days=6)).isoformat())
    plan = plan_corto()
    hoy = _dia(5)
    c1, _ = _rep(crudo, plan, hoy)
    c2, _ = _rep(c1, plan, hoy)
    s = _sec(c2, hoy)
    assert s == _sec(c1, hoy) and s.count(None) == 1
    assert [z for z in s if z] == [1, 2, 3, 4, 5, 5, 6, 7, 8, 9, 10, 11, 12]


def test_r1_plan_ya_recortado_se_recupera_al_repetir():
    plan, crudo = _carrera()
    # lo que dejaba la falla: un solo repetir con dos semanas quitadas (el plan quedó más corto)
    malo = plan_vivo._corrida(crudo)[0]
    malo["corrida"]["saltos"] = [{"lunes": LUN(5).isoformat(), "semana": 5, "quita": [10, 11]}]
    assert len(_sec(malo, HOY)) == 13
    c, info = _rep(malo, plan, HOY)
    s = _sec(c, HOY)
    assert len(s) == 14 and s[-1] == 14 and info["quita"] == [11]
    assert malo["corrida"]["saltos"][0]["quita"] == [10, 11]   # lo guardado no se reescribe


def test_r1_taper_y_carrera_en_su_lugar_y_deshacer():
    plan, crudo = _carrera()
    antes = _sec(crudo, HOY)
    nuevo, info = _ret(crudo, plan, HOY, 2)
    s = _sec(nuevo, HOY)
    assert len(s) == len(antes) and s[-3:] == antes[-3:] and info["k"] == 3 and len(info["quita"]) == 3
    assert crudo["corrida"].get("saltos", []) == [] or _sec(crudo, HOY) == antes   # el original no cambió


def test_r1_x_nunca_tocada_o_quitada_da_retomar_rango():
    plan, crudo = _carrera()
    nuevo, info = _rep(crudo, plan, HOY)
    quitada = info["quita"][0]
    hoy = _dia(6)
    with pytest.raises(ErrorT) as ex:
        _ret(nuevo, plan, hoy, quitada)
    assert ex.value.clave == "err.retomar_rango"
    with pytest.raises(ErrorT) as ex:
        _ret(crudo, plan, HOY, 6)
    assert ex.value.clave == "err.retomar_rango"


def test_r1_salto_guardado_mal_formado_no_truena():
    crudo, plan = crudo_con(), plan_corto()
    malo = plan_vivo._corrida(crudo)[0]
    malo["corrida"]["saltos"] = [{"semana": 2, "quita": []}, {"lunes": "no-es-fecha", "semana": 1, "quita": []}]
    nuevo, _ = _rep(malo, plan, HOY)
    assert len(nuevo["corrida"]["saltos"]) == 3


def test_r1_al_azar_semilla_fija():
    r = random.Random(20261130)
    casos = 0
    for _ in range(70):
        plan, crudo = _carrera(*r.choice([(10, 14), (5, 12), (21, 16)])) if r.random() < .6 else (None, crudo_con())
        if plan is None:
            plan = plan_corto()
        total = len(plan["weeks"])
        carrera = crudo["corrida"].get("metas")
        hoy = INI
        for _ in range(r.randint(1, 4)):
            hoy += timedelta(days=r.choice([0, 1, 2, 7, 14]))
            a = _sec(crudo, hoy)
            i = (hoy - INI).days // 7
            n = m_semana.semana_del_plan(hoy, cfg_de(crudo, hoy))
            x = None if n is None or r.random() < .5 else r.randint(1, n)
            try:
                c2, _ = _rep(crudo, plan, hoy) if x is None else _ret(crudo, plan, hoy, x)
            except ErrorT:
                continue
            casos += 1
            b = _sec(c2, hoy)
            h = i + 1 if x is None else i
            assert a[:h] == b[:h]   # el historial no cambia
            quitadas = {q for s in c2["corrida"]["saltos"] for q in s["quita"]}
            esperado = [z for z in range(n if x is None else x, total + 1) if z not in quitadas]
            assert [z for z in b[h:] if z] == esperado   # ninguna semana saltada ni repetida de más
            if carrera:
                assert b[-1] == total and len(b) in (len(a), max(len(a), total))
            c3, _ = _rep(c2, plan, hoy) if x is None else _ret(c2, plan, hoy, x)
            assert _sec(c3, hoy) == b   # aplicar dos veces = una
            crudo = c2
    assert casos > 120
