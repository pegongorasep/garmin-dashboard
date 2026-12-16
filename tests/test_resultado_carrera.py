"""`hoy.resultado_carrera`: la tarjeta «Tu resultado» (hoy, ayer o anteayer) de la carrera más nueva."""
from dashboard.construir.actividades import resultado_carrera


def carrera(dias, km, tiempo, comparacion=None):
    return {"fecha": f"2026-11-{25 - dias:02d}", "hace_dias": dias, "distancia_km": km, "tiempo_s": tiempo,
            "ritmo_s": round(tiempo / km), "km_mas_rapido_s": 380, "fc_prom": 158, "comparacion": comparacion, "nombre": "secreto"}


def test_ventana_de_tres_dias():
    for d in (0, 1, 2):
        assert resultado_carrera([carrera(d, 10.0, 3900)])["fecha"] == f"2026-11-{25 - d:02d}"
    assert resultado_carrera([carrera(3, 10.0, 3900)]) is None
    assert resultado_carrera([]) is None


def test_primera_mejor_y_no_mejor():
    sola = resultado_carrera([carrera(0, 10.02, 3912)])
    assert sola["primera"] is True and sola["mejor"] is None and sola["marca"] == "10k"
    mejor = resultado_carrera([carrera(0, 10.0, 3800), carrera(30, 10.3, 3900), carrera(60, 5.0, 100)])
    assert mejor["mejor"] is True and mejor["primera"] is False   # la de 5 km no es parecida
    peor = resultado_carrera([carrera(0, 10.0, 4000), carrera(30, 9.8, 3900)])
    assert peor["mejor"] is False


def test_solo_numeros_y_comparacion_tal_cual():
    cmp = {"fecha": "2026-11-08", "dif_tiempo_s": -133.0}
    r = resultado_carrera([carrera(1, 10.0, 3800, cmp)])
    assert r["comparacion"] is cmp and "nombre" not in r
    assert {"fecha", "distancia_km", "tiempo_s", "ritmo_s", "km_mas_rapido_s", "fc_prom", "mejor", "primera", "comparacion"} <= set(r)
