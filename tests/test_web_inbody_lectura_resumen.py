from web import cuerpo_forma as cf


def test_resumen_cuenta_leidos_nuevos_y_cambios():
    previo = {"fecha": "2025-10-25", "peso_kg": 87.2, "pgc": 26.0, "mme_kg": 36.9}
    leido = {"peso_kg": "87,2", "pgc": 26.4, "agua_l": 47.1, "agua_l_min": 39.2, "agua_l_max": 47.9, "peso_kg_pct": 125}
    r = cf.resumen_lectura(leido, previo, {**previo, **leido})
    assert r == {"leidos": 5, "antes": 3, "despues": 6, "nuevos": 3, "cambian": [("v", "pgc")]}
    assert cf.resumen_lectura(leido, None, leido)["antes"] is None
