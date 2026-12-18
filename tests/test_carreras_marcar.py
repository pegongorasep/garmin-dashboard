"""Celebraciones C3: qué corrida es carrera (`metricas/carreras.marcar`), la config nueva y el nombre ya no cuenta."""
import pytest

from dashboard.metricas import carreras as m_carreras
from dashboard.ajustes import ConfigError, normalizar_config
from dashboard.metricas.carreras import inicio_de, marcar, ref_de, ritmos_de, stats_carrera

BASE = {"run_types": ["running", "treadmill_running"]}


def corrida(dia, hora="07:00:00", km=10.0, **kw):
    return {"startTimeLocal": f"{dia} {hora}", "activityType": {"typeKey": "running"}, "distance": km * 1000, "duration": km * 360, **kw}


def cfg(*carreras, marcas=None):
    return {**BASE, "carreras_def": [{"fecha": f, "distancia_km": k} for f, k in carreras], "marcas_carrera": marcas or {}}


def si(lista, config):
    acts, _ = marcar(lista, None, config)
    return [a["carrera"] for a in acts]


def test_borde_del_diez_por_ciento():
    c = cfg(("2026-11-20", 10.0))
    assert si([corrida("2026-11-20", km=11.0)], c) == [True] and si([corrida("2026-11-20", km=9.0)], c) == [True]
    assert si([corrida("2026-11-20", km=11.01)], c) == [False] and si([corrida("2026-11-20", km=8.99)], c) == [False]
    assert si([corrida("2026-11-21", km=10.0)], c) == [False]   # otro día


def test_dos_corridas_el_mismo_dia_cuenta_la_mas_cercana():
    c = cfg(("2026-11-20", 10.0))
    dos = [corrida("2026-11-20", "06:00:00", km=10.6), corrida("2026-11-20", "18:00:00", km=10.1)]
    assert si(dos, c) == [False, True]
    assert si([corrida("2026-11-20", "05:00:00", km=3.0), *dos[:1]], c) == [False, True]   # la corta no cuenta


def test_garmin_cuenta_siempre_ademas_de_la_agregada():
    c = cfg(("2026-11-20", 10.0))
    dos = [corrida("2026-11-20", "06:00:00", km=21.0, eventType={"typeKey": "race"}), corrida("2026-11-20", "18:00:00", km=10.1)]
    assert si(dos, c) == [True, True]
    assert si([corrida("2026-05-01", km=5.0, eventType={"typeKey": "race"})], cfg()) == [True]


def test_sin_distancia_cuenta_la_mas_larga_del_dia():
    c = cfg(("2026-11-20", None))
    assert si([corrida("2026-11-20", "06:00:00", km=4.0), corrida("2026-11-20", "18:00:00", km=7.0)], c) == [False, True]


def test_el_nombre_no_cuenta_y_la_bandera_vieja_del_tubo_se_ignora():
    a = corrida("2026-11-20", activityName="Carrera 10K", es_carrera=True)
    assert si([a], cfg()) == [False]
    assert m_carreras.es_carrera(a, {**BASE, "carreras": []})   # la del tubo sigue igual: decide qué detalle baja


def test_marca_manual_gana_a_todo_y_quita():
    a, b = corrida("2026-11-20", "06:00:00", km=10.0), corrida("2026-11-22", km=5.0, eventType={"typeKey": "race"})
    c = cfg(("2026-11-20", 10.0), marcas={inicio_de(a): False, inicio_de(b): False, "2026-11-23T07:00": True})
    assert si([a, b, corrida("2026-11-23", km=5.0)], c) == [False, False, True]


def test_historial_y_actividades_se_deciden_igual_y_sin_tocar_las_otras():
    reciente = corrida("2026-11-20", km=10.0)
    ciclo = {"startTimeLocal": "2026-11-20 08:00:00", "activityType": {"typeKey": "cycling"}, "distance": 10000.0}
    acts, hist = marcar([reciente, ciclo], [dict(reciente), corrida("2025-05-03", km=10.0, eventType={"typeKey": "race"})], cfg(("2026-11-20", 10.0)))
    assert [a.get("carrera") for a in acts] == [True, None] and [h["carrera"] for h in hist] == [True, True]
    assert marcar([], None, cfg())[1] is None and "carrera" not in reciente   # copia: no muta


def test_config_de_mano_con_fechas_sueltas():
    assert si([corrida("2026-11-21", km=3.0)], {**BASE, "carreras": ["2026-11-21"]}) == [True]


def test_ref_opaco_y_estable():
    a = corrida("2026-11-20")
    assert ref_de(a) == ref_de(dict(a)) and len(ref_de(a)) == 10 and "2026" not in ref_de(a)
    assert inicio_de(a) == "2026-11-20T07:00"


def test_ritmos_de_la_serie_si_no_hay_ritmos_km():
    serie = [[s, s * 3, 150] for s in range(0, 401, 5)]   # 3 m/s durante 400 s: 1200 m, un km completo en 333 s
    assert ritmos_de({"serie": serie}) == [333]   # un km completo en 1000 s... a 3 m/s la serie llega a 3000 m
    assert ritmos_de({"ritmos_km": [300], "serie": serie}) == [300] and ritmos_de({}) == []
    assert stats_carrera(corrida("2026-11-20", km=3.0), {}, {**BASE, "max_hr": 190})["km"] is None


def base_cfg(**corrida_extra):
    return normalizar_config({"perfil": {"zona_horaria": "America/Merida", "fc_max": 190},
                              "corrida": {"inicio": "2026-11-09", **corrida_extra}})


def test_config_sin_claves_nuevas_y_valores_raros():
    c = base_cfg()
    assert c["carreras"] == [] and c["carreras_def"] == [] and c["marcas_carrera"] == {}
    c = base_cfg(carreras=["2026-11-21", {"fecha": "2026-05-02", "distancia_km": "10"}, {"fecha": "2026-06-01", "distancia_km": "raro"}, "2026-11-21"],
                 metas=[{"id": "a", "fecha": "2027-01-10", "distancia_km": 10}],
                 marcas_carrera={"2026-11-20T07:00": True, "mal": True, "2026-11-21T07:00": "sí", "2026-11-22T07:00": False})
    assert c["carreras"] == ["2026-05-02", "2026-06-01", "2026-11-21", "2027-01-10"]
    assert c["carreras_def"] == [{"fecha": "2026-05-02", "distancia_km": 10.0}, {"fecha": "2026-06-01", "distancia_km": None},
                                 {"fecha": "2026-11-21", "distancia_km": None}, {"fecha": "2027-01-10", "distancia_km": 10.0}]
    assert c["marcas_carrera"] == {"2026-11-20T07:00": True, "2026-11-22T07:00": False}
    assert base_cfg(marcas_carrera="x")["marcas_carrera"] == {}
    with pytest.raises(ConfigError):
        base_cfg(carreras=[{"fecha": "mañana"}])
