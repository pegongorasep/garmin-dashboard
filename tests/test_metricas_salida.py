"""dashboard/metricas/salida.py: rutas sintéticas (puro)."""
import math
from datetime import datetime

from dashboard.metricas import salida as s

LAT0, LON0 = 19.4, -99.1
M_LAT = 111_195   # metros por grado de latitud (aprox.)


def ruta(tramos, prec=5.0):
    """tramos = [(segundos, m/s)]; un punto por segundo yendo al norte. Devuelve (puntos, fin_s)."""
    puntos, t, norte = [], 0, 0.0
    puntos.append([0, LAT0, LON0, prec, None])
    for seg, v in tramos:
        for _ in range(seg):
            t += 1
            norte += v
            puntos.append([t * 1000, LAT0 + norte / M_LAT, LON0, prec, None])
    return puntos, t


def test_haversine():
    assert abs(s.haversine(LAT0, LON0, LAT0 + 1 / M_LAT * 1000, LON0) - 1000) < 5
    assert s.haversine(LAT0, LON0, LAT0, LON0) == 0


def test_caminata_5km():
    v = 5000 / 3600   # 5 km/h
    p, fin = ruta([(3600, v)])
    r = s.analizar(p, [], fin)
    assert abs(r["distancia_m"] - 5000) < 40 and r["tipo"] == "caminar"
    assert r["movimiento_s"] == r["duracion_s"] == 3600 and 715 < r["ritmo_s_km"] < 725   # 12:00 min/km


def test_corrida():
    p, fin = ruta([(1800, 3.0)])   # 5:33 min/km
    r = s.analizar(p, [], fin)
    assert r["tipo"] == "correr" and abs(r["distancia_m"] - 5400) < 40 and 330 < r["ritmo_s_km"] < 336


def test_intervalos_corre_camina_25_por_ciento():
    # 1 min corriendo y 3 min caminando, 6 veces: 25 % del movimiento va rápido
    p, fin = ruta([(60, 3.0), (180, 1.2)] * 6)
    assert s.analizar(p, [], fin)["tipo"] == "correr"


def test_poco_trote_sigue_siendo_caminata():
    p, fin = ruta([(60, 3.0), (540, 1.2)] * 3)   # 10 % rápido
    assert s.analizar(p, [], fin)["tipo"] == "caminar"


def test_puntos_malos_se_descartan():
    p, fin = ruta([(600, 1.5)])
    sano = s.analizar(p, [], fin)
    malos = [list(x) for x in p]
    malos[100][3] = 80                                  # mala precisión
    malos[200] = [200_000, LAT0 + 0.5, LON0, 5, None]   # salto de 55 km en 1 s
    malos.append("basura")
    malos.append([700_000, None, 1, 5, None])
    r = s.analizar(malos, [], fin)
    assert abs(r["distancia_m"] - sano["distancia_m"]) < 15 and r["puntos"] == len(p) - 2


def test_pausa_no_cuenta_ni_tiempo_ni_distancia():
    p, fin = ruta([(600, 1.5)])
    con = s.analizar(p, [[200_000, 400_000]], fin)   # 200 s en pausa mientras «se movía»
    assert con["duracion_s"] == 400 and abs(con["movimiento_s"] - 400) <= 1
    assert abs(con["distancia_m"] - 600) < 10   # 400 s * 1.5 m/s


def test_parado_largo_se_descuenta_y_corto_no():
    p, fin = ruta([(300, 1.5), (60, 0.0), (300, 1.5)])
    r = s.analizar(p, [], fin)
    assert r["duracion_s"] == 660 and abs(r["movimiento_s"] - 600) <= 1
    p2, fin2 = ruta([(300, 1.5), (8, 0.0), (300, 1.5)])   # semáforo de 8 s: sigue contando
    assert s.analizar(p2, [], fin2)["movimiento_s"] == 608


def test_sin_puntos_o_uno_solo():
    assert s.analizar([], [], 0)["distancia_m"] == 0
    r = s.analizar([[0, LAT0, LON0, 5, None]], [], 0)
    assert r["distancia_m"] == 0 and r["ritmo_s_km"] is None and r["tipo"] == "caminar"


def test_fraccion_encimada():
    d = lambda h, m: datetime(2026, 12, 1, h, m)   # noqa: E731
    assert s.fraccion_encimada(d(7, 0), d(8, 0), d(7, 15), d(9, 0)) == 0.75
    assert s.fraccion_encimada(d(7, 0), d(8, 0), d(9, 0), d(10, 0)) == 0
    assert math.isclose(s.fraccion_encimada(d(7, 0), d(8, 0), d(6, 0), d(7, 30)), 0.5)
