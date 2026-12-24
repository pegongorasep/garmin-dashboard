"""Tu viaje V1: rutas en yaml y cuentas puras (dashboard/viaje.py)."""
from datetime import date

import pytest

import viaje
from dashboard import viaje as v

D = date


def test_el_yaml_de_yucatan_vale():
    y = viaje.cargar("yucatan")
    assert [r["id"] for r in y["rutas"]] == ["progreso", "izamal", "chichen", "campeche", "cancun", "bacalar", "vuelta"]
    assert [r["id"] for r in y["grupo"]] == [r["id"] for r in y["rutas"]]   # the ladder exists in personal and in group
    assert [r["km"] for r in y["rutas"]] == [30, 40, 50, 60, 80, 100, 200]
    assert [r["km"] for r in y["grupo"]] == [30, 40, 50, 60, 80, 100, 120]   # per person
    assert viaje.ruta_de("yucatan", "cancun", grupo=True)["km"] == 80
    assert viaje.ruta_de("yucatan", "nada") is None


def test_las_ciudades_con_escenas_son_el_inicio_y_los_destinos():
    lista = viaje.ciudades()
    assert [c["id"] for c in lista] == ["merida", "progreso", "izamal", "chichen_itza", "campeche", "cancun", "bacalar",
                                        "la_haya", "keukenhof", "kinderdijk", "amsterdam", "giethoorn", "maastricht", "groninga",
                                        "oviedo", "salas", "pola_allande", "grandas", "lugo", "santiago", "fisterra"]
    por = {c["id"]: c for c in lista}
    # ida: sale de Mérida y llega al destino; regreso: sale del destino hacia Mérida
    assert por["merida"]["salida"] == {"nombre": "Progreso", "km": 30, "dibujo": "faro"}
    assert por["merida"]["llegada"] == {"nombre": "Mérida", "km": 30, "dibujo": "merida"}
    assert por["izamal"]["salida"] == {"nombre": "Mérida", "km": 40, "dibujo": "merida"}
    assert por["izamal"]["llegada"] == {"nombre": "Izamal", "km": 40, "dibujo": "convento"}


def test_el_lector_rechaza_rutas_mal_armadas():
    base = {"pais": "x", "inicio": ["a", "A", 0, 0, "a"], "costa": [], "rutas": [], "grupo": []}
    ruta = lambda **k: {"id": "r", "nombre": "R", "km": 20, "paradas": [["p", "P", 0, 0, 10, "a"], ["q", "Q", 0, 0, 20, "a"]], **k}  # noqa: E731
    viaje.validar({**base, "rutas": [ruta()], "grupo": [ruta()]}, "x")
    for mala, texto in [(ruta(km=25), "última parada"), (ruta(paradas=[["p", "P", 0, 0, 10, "a"], ["q", "Q", 0, 0, 10, "a"]], km=10), "creciendo"),
                        (ruta(paradas=[]), "sin paradas")]:
        with pytest.raises(viaje.ViajeError, match=texto):
            viaje.validar({**base, "rutas": [mala], "grupo": [ruta()]}, "x")
    with pytest.raises(viaje.ViajeError, match="repetido"):
        viaje.validar({**base, "rutas": [ruta(), ruta()], "grupo": [ruta()]}, "x")


def test_avance_y_sobrante():
    r = viaje.ruta_de("yucatan", "izamal")   # 40 km, Tixkokob at 14
    a = v.avance(r, 20)
    assert a["actual"]["nombre"] == "Tixkokob" and a["siguiente"]["nombre"] == "Izamal" and a["pct"] == 50 and not a["llego"]
    assert v.avance(r, 5)["actual"] is None
    z = v.avance(r, 45)
    assert z["llego"] and z["pct"] == 100 and z["sobrante"] == 5 and z["km"] == 40 and z["siguiente"] is None


def test_llegada_encuentra_la_actividad_que_cruza():
    acts = [(D(2026, 12, 3), 30.0), (D(2026, 12, 1), 25.0), (D(2026, 12, 5), 20.0), (D(2026, 12, 9), 10.0)]
    ll = v.llegada(acts, 70, D(2026, 12, 1))
    assert ll == {"fecha": D(2026, 12, 5), "km_al_cruzar": 75.0, "sobrante": 5.0}
    assert v.llegada(acts, 70, D(2026, 12, 1)) == ll   # idempotente
    assert v.llegada(acts[:2], 70, D(2026, 12, 1)) is None
    assert v.llegada(acts, 70, D(2026, 12, 4)) is None   # antes de `desde` no cuenta
    assert v.llegada(acts, 70, D(2026, 12, 1), descuento_km=10)["fecha"] == D(2026, 12, 9)


def test_km_tramo_descuento_y_fijo():
    acts = [(D(2026, 12, 1), 10.0), (D(2026, 12, 2), 5.0)]
    assert v.km_tramo(acts, D(2026, 12, 2)) == 5
    assert v.km_tramo(acts, D(2026, 12, 1), descuento_km=4) == 11
    assert v.km_tramo(acts, D(2026, 12, 1), descuento_km=99) == 0   # nunca menos de 0
    assert v.km_tramo([], D(2026, 12, 1), 0, km_fijo=7) == 7


def test_reparto_alfabetico_grises_sin_nombre():
    tramos = [{"usuario_id": 2, "nombre": "Zoe", "km": 30, "cerrado": False}, {"usuario_id": 1, "nombre": "Ana", "km": 20, "cerrado": False},
              {"usuario_id": 1, "nombre": "Ana", "km": 10, "cerrado": True},
              {"usuario_id": 3, "nombre": "Beto", "km": 40, "cerrado": True}, {"usuario_id": None, "nombre": None, "km": 5, "cerrado": True}]
    r = v.reparto(tramos, 100)
    assert [(f["nombre"], f["km"], f["gris"]) for f in r] == [("Ana", 30, False), ("Zoe", 30, False), (None, 5, True), (None, 40, True)]
    assert r[0]["pct"] == 30 and all("Beto" not in str(f) for f in r)


def test_ruta_recomendada_cerca_de_seis_semanas():
    rutas = viaje.cargar("yucatan")["rutas"]
    assert v.recomendada(rutas, 20) == "bacalar"    # 100/20 = 5 (la de 200 km: 10)
    assert v.recomendada(rutas, 40) == "vuelta"   # 200/40 = 5; bacalar 2.5 y campeche 1.5 están más lejos de 6
    assert v.recomendada(rutas, 0) == "progreso"
    assert v.ritmo_semanal([(D(2026, 12, 1), 28.0), (D(2026, 10, 1), 99.0)], D(2026, 12, 10)) == 7.0


def test_previos_acumula_y_vuelve_a_cero_al_llegar():
    assert v.previos([], 70) == 0
    assert v.previos([30], 70) == 30
    assert v.previos([30, 25], 70) == 55
    assert v.previos([30, 40], 70) == 0      # 30 + 40 = ruta: ya llegó
    assert v.previos([70, 20], 70) == 20     # repetirla empieza de cero
    assert v.previos([69.995], 70) == 0      # tolerancia


# --- V5a: piezas puras del viaje de grupo --------------------------------------------------------------------------------------
def test_eventos_netos_quitan_el_descuento_de_lo_primero():
    acts = [(D(2026, 12, 2), 4.0), (D(2026, 12, 1), 3.0), (D(2026, 11, 30), 9.0)]
    assert v.eventos_netos(acts, D(2026, 12, 1), 0) == [(D(2026, 12, 1), 3.0), (D(2026, 12, 2), 4.0)]
    assert v.eventos_netos(acts, D(2026, 12, 1), 5) == [(D(2026, 12, 2), 2.0)]
    assert v.eventos_netos(acts, D(2026, 12, 1), 99) == []
    assert sum(k for _, k in v.eventos_netos(acts, D(2026, 12, 1), 2.5)) == v.km_tramo(acts, D(2026, 12, 1), 2.5)


def test_llegada_grupo_recorta_la_que_cruza_y_ordena_por_fecha_y_usuario():
    ev = [(D(2026, 12, 3), 1, 11, 10.0), (D(2026, 12, 2), 3, 13, 12.0), (D(2026, 12, 2), 2, 12, 12.0), (D(2026, 12, 4), 1, 11, 9.0)]
    r = v.llegada_grupo(5.0, ev, 35.0)
    assert r["fecha"] == D(2026, 12, 3) and r["aportes"] == {12: 12.0, 13: 12.0, 11: 6.0}   # 5 fijos + 12 + 12 + 6 = 35
    assert sum(r["aportes"].values()) == 30.0
    assert v.llegada_grupo(5.0, ev, 100.0) is None
    assert v.llegada_grupo(40.0, ev, 35.0) == {"fecha": None, "aportes": {}}
    assert v.llegada_grupo(0.0, [(D(2026, 12, 1), 1, 1, 35.0)], 35.0)["aportes"] == {1: 35.0}
    assert v.llegada_grupo(0.0, ev, 35.0) == v.llegada_grupo(0.0, list(reversed(ev)), 35.0)   # determinista


def test_redondear_reparto_suma_exacto():
    r = v.redondear_reparto([33.333, 33.333, 33.333], 100.0)
    assert round(sum(r), 1) == 100.0 and sorted(r) == [33.3, 33.3, 33.4]
    assert round(sum(v.redondear_reparto([1.04, 1.04, 1.04], 3.1)), 1) == 3.1
    assert v.redondear_reparto([0.0, 0.0], 0.0) == [0.0, 0.0]


def _filas(*km, yo=None):
    return [{"n": i, "km": k, "yo": i == yo} for i, k in enumerate(km)]


def _con_foto(filas, *con):
    return [{**f, "foto": "/f" if f["n"] in con else None} for f in filas]


def _turnos(salen):
    return {f["n"]: f["turno"] for f in salen}


def test_peloton_tu_siempre_y_despues_quienes_mas_llevan_en_el_orden_recibido():
    salen, pueden = v.peloton(_filas(3, 9, 1, 0.9, 8, 7, 6, yo=3), 3, 3)   # tú sin 1 km: sales igual
    assert [f["n"] for f in salen] == [1, 3, 4] and pueden == 7 and all(f["mapa"] for f in salen)
    assert _turnos(salen) == {3: 0, 1: 1, 4: 2}
    salen, _ = v.peloton(_filas(3, 9, 1, 0.9, 8, 7, 6, yo=2), 5, 3)
    assert [f["n"] for f in salen] == [1, 2, 4, 5, 6] and [f["n"] for f in salen if f["mapa"]] == [1, 2, 4]


def test_peloton_llena_con_quienes_no_llevan_km_por_orden():
    salen, pueden = v.peloton(_filas(0, 5, 0.9, 0, yo=3), 3, 3)   # 0.9 cuenta como nada: gana el orden
    assert [f["n"] for f in salen] == [0, 1, 3] and pueden == 4
    salen, _ = v.peloton(_filas(0, 0.5, 0, 0.9, 0, 0, yo=5), 3, 3)
    assert [f["n"] for f in salen] == [0, 1, 5]
    assert v.peloton(_filas(0, yo=0))[0][0]["n"] == 0 and v.peloton([]) == ([], 0)


def test_peloton_empate_de_km_gana_quien_tiene_foto_y_luego_el_orden():
    filas = _con_foto(_filas(5, 5, 5, 5, yo=None), 2, 3)
    assert _turnos(v.peloton(filas, 4, 4)[0]) == {2: 0, 3: 1, 0: 2, 1: 3}
    assert _turnos(v.peloton(_con_foto(_filas(5, 5), 1), 2, 2)[0]) == {1: 0, 0: 1}
    assert _turnos(v.peloton(_filas(5, 5), 2, 2)[0]) == {0: 0, 1: 1}   # sin clave foto tampoco truena


def test_peloton_12_31_y_12_34_empatan_al_redondear():
    salen, _ = v.peloton(_con_foto(_filas(12.34, 12.31), 1), 2, 2)
    assert _turnos(salen) == {1: 0, 0: 1}   # empatan en 12.3: gana la foto
    assert _turnos(v.peloton(_filas(12.34, 12.36), 2, 2)[0]) == {1: 0, 0: 1}   # 12.3 contra 12.4: gana más km


def test_peloton_menos_de_un_km_cuenta_como_cero_y_mas_km_sin_foto_gana():
    salen, _ = v.peloton(_con_foto(_filas(0.9, 0.0, 1.0), 0), 3, 3)
    assert _turnos(salen) == {2: 0, 0: 1, 1: 2}   # 0.9 = 0: Ana con foto va antes que quien no tiene nada; 1.0 sí cuenta
    salen, _ = v.peloton(_con_foto(_filas(2.0, 9.0), 0), 2, 2)
    assert _turnos(salen) == {1: 0, 0: 1}   # más km sin foto gana a menos km con foto


def test_peloton_tu_siempre_aunque_sin_foto_y_sin_km():
    salen, _ = v.peloton(_con_foto(_filas(0, 8, 9, yo=0), 1, 2), 2, 2)
    assert _turnos(salen) == {0: 0, 2: 1}


def test_peloton_muchos_en_el_mapa_y_mas_mapa():
    salen, pueden = v.peloton(_filas(*range(1, 11), yo=0), 8, 6)
    assert pueden == 10 and len(salen) == 8 and sum(f["mapa"] for f in salen) == 6
    assert sorted(f["turno"] for f in salen) == list(range(8)) and [f["n"] for f in salen] == sorted(f["n"] for f in salen)
    assert all(f["mapa"] == (f["turno"] < 6) for f in salen)


def test_siguiente_tramo():
    from types import SimpleNamespace as N
    ant = N(desde=date(2026, 1, 5), descuento_km=None, km_fijo=3.5, previo_km=2.0)
    assert v.siguiente_tramo(ant, date(2026, 2, 1), 9.0) == (date(2026, 1, 5), 3.5, 2.0)
    assert v.siguiente_tramo(None, date(2026, 2, 1), 9.0) == (date(2026, 2, 1), 0.0, 9.0)
    assert v.siguiente_tramo(None, date(2026, 2, 1)) == (date(2026, 2, 1), 0.0, None)


def test_tipo_y_puntos_del_lector():
    base = {"pais": "x", "inicio": ["a", "A", 0, 0, "a"], "costa": []}
    r = {"id": "r", "nombre": "R", "km": 20, "paradas": [["p", "P", 0, 0, 10, "a"], ["q", "Q", 0, 0, 20, "a"]]}
    ok = viaje.validar({**base, "rutas": [r], "grupo": [r]}, "x")
    assert ok["tipo"] == "region" and ok["puntos"] == []
    r4 = {"id": "r4", "nombre": "R", "km": 40, "paradas": [["p", "P", 0, 0, 10, "a"], ["q", "Q", 0, 0, 20, "a"], ["s", "S", 0, 0, 30, "a"], ["t", "T", 0, 0, 40, "a"]]}
    assert viaje.validar({**base, "tipo": "camino", "puntos": ["p", "q", "s", "t"], "rutas": [r4], "grupo": [r4]}, "x")["puntos"] == ["p", "q", "s", "t"]
    with pytest.raises(viaje.ViajeError, match="al menos 4"):
        viaje.validar({**base, "tipo": "camino", "puntos": ["p", "q"], "rutas": [r], "grupo": [r]}, "x")
    with pytest.raises(viaje.ViajeError, match="tipo"):
        viaje.validar({**base, "tipo": "otro", "rutas": [r], "grupo": [r]}, "x")
    with pytest.raises(viaje.ViajeError, match="no existe"):
        viaje.validar({**base, "puntos": ["zzz"], "rutas": [r], "grupo": [r]}, "x")


def test_duration_pace_needs_a_few_active_days():
    from datetime import date
    hoy = date(2026, 12, 10)
    one_walk = [(date(2026, 12, 9), 3.4)]
    assert v.ritmo_semanal(one_walk, hoy) > 0 and v.ritmo_para_texto([one_walk], hoy) == 0.0   # one walk: say nothing, not «unos 10 meses»
    two_people_same_day = [[(date(2026, 12, 9), 3.4)], [(date(2026, 12, 9), 2.0)]]
    assert v.ritmo_para_texto(two_people_same_day, hoy) == 0.0
    three_days = [(date(2026, 12, d), 3.0) for d in (3, 6, 9)]
    # A newcomer's km are spread over the days since the first active day (at least a week), not over four weeks:
    # 20 km in the first week must not read as «unos 3 meses» for 65 km.
    assert v.ritmo_semanal(three_days, hoy) == 9.0 / 4
    assert v.ritmo_para_texto([three_days], hoy) == 9.0 / (8 / 7)
    assert v.ritmo_para_texto([[(date(2026, 12, 3), 3.0)], [(date(2026, 12, 6), 3.0), (date(2026, 12, 9), 3.0)]], hoy) == 9.0 / (8 / 7)
    first_week = [(date(2026, 12, d), 4.0) for d in (7, 8, 9, 10)]
    assert v.ritmo_para_texto([first_week], hoy) == 16.0   # four days in: counted as one full week, never less
    old_hand = [(date(2026, 11, d), 5.0) for d in (13, 20, 27)] + [(date(2026, 12, 4), 5.0)]
    assert v.ritmo_para_texto([old_hand], hoy) == v.ritmo_semanal(old_hand, hoy) == 5.0   # a full window: unchanged


def test_group_recommendation_scales_with_members():
    rutas = [{"id": "c", "km": 10.0}, {"id": "m", "km": 60.0}, {"id": "l", "km": 120.0}, {"id": "xl", "km": 300.0}]
    # nobody has history: members × the default weekly km, never «the shortest» for a group of three
    assert v.ritmo_de_grupo([0.0, 0.0, 0.0]) == 3 * v.RITMO_DEFECTO_PERSONA
    assert v.recomendada(rutas, v.ritmo_de_grupo([0.0, 0.0, 0.0]), 6) != "c"
    # a member with history counts what they really walk; one without counts the default
    assert v.ritmo_de_grupo([20.0, 0.0]) == 20.0 + v.RITMO_DEFECTO_PERSONA
    assert v.ritmo_de_grupo([10.0, 12.0]) == 22.0
    assert v.ritmo_de_grupo([]) == v.RITMO_DEFECTO_PERSONA
    assert v.recomendada(rutas, v.ritmo_de_grupo([10.0, 10.0, 10.0]), 6) == "l"
