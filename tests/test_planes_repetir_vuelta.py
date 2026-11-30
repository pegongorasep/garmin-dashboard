"""Repetir R2: los viajes y las carreras de paso caen en su vuelta (semana real), no en todas las vueltas de un número."""
import copy
import json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import planes_v6
from ayudas import CONFIG, INI, cfg_de, fixture
from dashboard import build
from dashboard.ajustes import normalizar_config
from dashboard.construir import comun
from web import plan_vivo

LUN = lambda i: INI + timedelta(weeks=i)   # noqa: E731  lunes del calendario i (0 = primera)
SALTO = [{"lunes": LUN(5).isoformat(), "semana": 5, "quita": []}]   # el calendario va 1 2 3 4 5 5 6 ...: i=4 e i=5 son la 5


def plan_base():
    return planes_v6.generar(normalizar_config(CONFIG))


def crudo_con_salto(saltos=SALTO):
    c = copy.deepcopy(CONFIG)
    c["corrida"] = {**(c.get("corrida") or {}), "saltos": saltos}
    return c


def con_viaje(crudo, *indices):
    for i in indices:
        crudo = plan_vivo.agregar_evento(crudo, "viaje", LUN(i).isoformat(), (LUN(i) + timedelta(days=4)).isoformat(), correr=True)
    return crudo


def con_carrera(crudo, i, km=10):
    return plan_vivo.agregar_carrera(crudo, (LUN(i) + timedelta(days=5)).isoformat(), km, "10K de prueba")


def efectivo(crudo, hoy=LUN(8)):
    plan = plan_base()
    return plan, plan_vivo.plan_efectivo(plan, cfg_de(crudo, hoy))


def semana5(plan, lunes):
    return comun.semana_en(plan, 5, lunes)


def es_viaje(w):
    return w.get("evento") == "viaje"


def es_carrera(w):
    return any(s["name"].startswith("Carrera: ") for s in w["sessions"])


def test_viaje_en_la_primera_vuelta():
    base, p = efectivo(con_viaje(crudo_con_salto(), 4))
    assert es_viaje(semana5(p, LUN(4))) and not es_viaje(semana5(p, LUN(5)))
    assert not es_viaje(p["weeks"][4]) and list(p["por_lunes"]) == [LUN(4).isoformat()]   # weeks = la última vuelta
    assert base["weeks"][4] == p["weeks"][4] and "por_lunes" not in base


def test_viaje_en_la_segunda_vuelta():
    _, p = efectivo(con_viaje(crudo_con_salto(), 5))
    assert es_viaje(semana5(p, LUN(5))) and not es_viaje(semana5(p, LUN(4)))
    assert es_viaje(p["weeks"][4]) and list(p["por_lunes"]) == [LUN(4).isoformat()]


def test_viaje_en_las_dos_vueltas():
    _, p = efectivo(con_viaje(crudo_con_salto(), 4, 5))
    assert es_viaje(semana5(p, LUN(4))) and es_viaje(semana5(p, LUN(5))) and "por_lunes" not in p


def test_carrera_de_paso_en_la_primera_la_segunda_y_las_dos():
    _, p = efectivo(con_carrera(crudo_con_salto(), 4))
    assert es_carrera(semana5(p, LUN(4))) and not es_carrera(semana5(p, LUN(5)))
    _, p = efectivo(con_carrera(crudo_con_salto(), 5))
    assert es_carrera(semana5(p, LUN(5))) and not es_carrera(semana5(p, LUN(4)))
    _, p = efectivo(con_carrera(con_carrera(crudo_con_salto(), 4), 5))
    assert es_carrera(semana5(p, LUN(4))) and es_carrera(semana5(p, LUN(5))) and "por_lunes" not in p


def test_viaje_y_carrera_juntos_en_una_vuelta():
    _, p = efectivo(con_carrera(con_viaje(crudo_con_salto(), 5), 4))
    assert es_carrera(semana5(p, LUN(4))) and not es_viaje(semana5(p, LUN(4)))
    assert es_viaje(semana5(p, LUN(5))) and not es_carrera(semana5(p, LUN(5)))


def test_con_pausa_antes_las_fechas_siguen_siendo_las_reales():
    crudo = crudo_con_salto([{"lunes": LUN(6).isoformat(), "semana": 5, "quita": []}])
    crudo = plan_vivo.agregar_evento(crudo, "enfermedad", LUN(1).isoformat(), (LUN(1) + timedelta(days=4)).isoformat())
    cfg = cfg_de(crudo, LUN(9))
    assert cfg["pausas"] == [LUN(1).isoformat()]
    crudo = con_viaje(crudo, 5)   # con la pausa, el calendario 5 es la semana 4 del plan y el 6 y el 7 son la 5
    _, p = efectivo(crudo, LUN(9))
    sec = [n for n in normalizar_y_secuencia(crudo)]
    assert sec[:8] == [1, None, 2, 3, 4, 5, 5, 6]
    assert es_viaje(comun.semana_en(p, 4, LUN(5)))   # el viaje es de la semana 4 del plan
    assert not es_viaje(comun.semana_en(p, 5, LUN(6))) and not es_viaje(comun.semana_en(p, 5, LUN(7)))


def normalizar_y_secuencia(crudo):
    from dashboard.metricas import semana as mt_semana
    return mt_semana.secuencia_de(cfg_de(crudo, LUN(9)))


def test_sin_semanas_repetidas_es_identico():
    crudo = con_carrera(con_viaje(CONFIG, 4), 6)
    plan, p = efectivo(crudo)
    assert "por_lunes" not in p
    esperado = copy.deepcopy(plan)
    esperado["weeks"][4] = {**plan["weeks"][4], "kind": "descarga", "evento": "viaje", "focus": "Viaje · 2 Z2 cortas",
                            "sessions": plan_vivo._z2_cortas(plan["weeks"][4], 2)}
    esperado["weeks"][6] = plan_vivo._sesion_carrera(plan["weeks"][6], {"nombre": "10K de prueba", "distancia_km": 10.0})
    assert json.dumps(p, sort_keys=True) == json.dumps(esperado, sort_keys=True)


def test_el_plan_guardado_no_se_toca():
    plan = plan_base()
    antes = copy.deepcopy(plan)
    plan_vivo.plan_efectivo(plan, cfg_de(con_viaje(crudo_con_salto(), 4), LUN(8)))
    assert plan == antes


def test_la_semana_pasada_conserva_su_resultado_al_repetir():
    """Viaje en el calendario 4 (semana 5); hoy en el 5 (semana 6). Al repetir desde la 5 la semana pasada sigue igual y la nueva vuelta no hereda el viaje."""
    hoy = datetime.combine(LUN(5) + timedelta(days=2), datetime.min.time(), tzinfo=ZoneInfo("America/Merida"))
    antes_crudo = con_viaje(CONFIG, 4)
    plan = plan_base()
    data = fixture()
    dia = (LUN(4) + timedelta(days=1)).isoformat()
    data["activities"] = [{**data["activities"][0], "activityId": 7, "startTimeLocal": f"{dia} 18:00:00", "duration": 1500.0}]

    def semanas(crudo):
        cfg = cfg_de(crudo, hoy.date())
        ef = plan_vivo.plan_efectivo(plan, cfg)
        out = build.build(data, ef, cfg, hoy)
        return {s["inicio"]: s for s in out["semanas_hoy"]}

    antes = semanas(antes_crudo)
    despues_crudo, _ = plan_vivo.retomar(antes_crudo, plan, cfg_de(antes_crudo, hoy.date()), hoy.date(), 5)
    despues = semanas(despues_crudo)
    pasada = LUN(4).isoformat()
    assert antes[pasada]["n"] == 5 and antes[pasada] == despues[pasada]
    assert antes[pasada]["plan"]["total"] == 2   # la semana de viaje: dos Z2 cortas
    assert despues[LUN(5).isoformat()]["n"] == 5 and despues[LUN(5).isoformat()]["plan"]["total"] != 2


def test_weeks_lleva_la_vuelta_que_toca_hoy():
    """Con viaje en la primera vuelta y la repetición el próximo lunes, Plan y el reloj muestran la de hoy; al llegar la segunda, la segunda."""
    crudo = con_viaje(crudo_con_salto(), 4)
    for i, viaje in ((2, True), (4, True), (5, False), (8, False)):
        p = plan_vivo.plan_efectivo(plan_base(), cfg_de(crudo, LUN(i)), LUN(i))
        assert es_viaje(p["weeks"][4]) is viaje
        assert es_viaje(semana5(p, LUN(4))) and not es_viaje(semana5(p, LUN(5)))
