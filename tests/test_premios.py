import pytest

from dashboard import premios
from viaje import PAISES, cargar

TABLA = {
    "yucatan": (35, 262, 523, 785),
    "holanda": (32, 179, 357, 536),
    "camino_primitivo": (47, 133, 267, 400),   # nested routes: the road is the 400 km to Fisterra, once
}


@pytest.mark.parametrize("zona", TABLA)
def test_umbrales_tabla(zona):
    assert tuple(premios.umbrales(zona).values()) == TABLA[zona]
    assert tuple(premios.umbrales(zona)) == premios.CLAVES


def test_mascotas_cubren_las_zonas():
    assert set(premios.MASCOTAS) == set(PAISES) == set(TABLA)


@pytest.mark.parametrize("zona", TABLA)
def test_ganados_en_los_bordes(zona):
    u = TABLA[zona]
    assert premios.ganados(zona, 0) == []
    assert premios.ganados(zona, u[0] - 0.1) == []
    assert premios.ganados(zona, u[0]) == ["baile1"]
    assert premios.ganados(zona, u[1]) == ["baile1", "baile2"]
    assert premios.ganados(zona, u[2] - 0.1) == ["baile1", "baile2"]
    assert premios.ganados(zona, u[3]) == list(premios.CLAVES)
    assert premios.ganados(zona, u[3] + 5000) == list(premios.CLAVES)


def test_siguiente():
    assert premios.siguiente("yucatan", 0) == {"clave": "baile1", "falta_km": 35}
    assert premios.siguiente("yucatan", 35) == {"clave": "baile2", "falta_km": 227}
    assert premios.siguiente("yucatan", 784.5) == {"clave": "mascota", "falta_km": 0.5}
    assert premios.siguiente("yucatan", 785) is None
    assert premios.siguiente("holanda", 9999) is None


@pytest.mark.parametrize("zona", TABLA)
def test_sello_oro(zona):
    todos = premios.destinos(zona)
    d = cargar(zona)
    assert todos == {r["paradas"][-1]["id"] for r in d["rutas"] + d["grupo"]}
    assert premios.sello_oro(zona, todos)
    assert premios.sello_oro(zona, todos | {"otro"})
    assert not premios.sello_oro(zona, set())
    assert not premios.sello_oro(zona, set(sorted(todos)[1:]))


# ---- points table (docs/PLAN_RUTAS_CAMINATA.md, R1) ----
def test_puntos_para_zonas_reales():
    assert premios.puntos_para("camino_primitivo") == {"baile1": 1, "baile2": 2, "baile3": 3, "mascota": 4}
    assert premios.puntos_para("yucatan") == {"baile1": 1, "baile2": 2, "baile3": 4, "mascota": 5}   # 7 distinct routes
    assert premios.puntos_para("holanda")["mascota"] == 5


@pytest.mark.parametrize("n,esperado", [(4, (1, 2, 3, 4)), (5, (1, 2, 3, 4)), (6, (1, 2, 3, 4)), (7, (1, 2, 4, 5)), (8, (1, 2, 4, 6)), (10, (1, 2, 4, 8))])
def test_puntos_region_tabla(monkeypatch, n, esperado):
    rutas = [{"id": f"r{i}"} for i in range(n - 1)]
    monkeypatch.setattr(premios, "cargar", lambda z: {"tipo": "region", "rutas": rutas, "grupo": [{"id": "r0"}, {"id": f"r{n - 1}"}], "puntos": []})
    premios.puntos_para.cache_clear()
    try:
        assert tuple(premios.puntos_para("x").values()) == esperado
        assert premios.debidos("x", 0) == []
        assert premios.debidos("x", 1) == ["baile1"]
        assert premios.debidos("x", esperado[3]) == list(premios.CLAVES)
    finally:
        premios.puntos_para.cache_clear()


def test_debidos_camino():
    assert premios.debidos("camino_primitivo", 2) == ["baile1", "baile2"]
    assert premios.debidos("camino_primitivo", 4) == list(premios.CLAVES)
