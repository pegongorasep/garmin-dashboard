import pytest

from dashboard import premios
from viaje import PAISES, cargar

TABLA = {
    "yucatan": (30, 187, 373, 560),
    "holanda": (30, 187, 373, 560),
    "camino_primitivo": (47, 133, 267, 400),   # nested routes: the road is the 400 km to Fisterra, once
}


@pytest.mark.parametrize("zona", TABLA)
def test_umbrales_tabla(zona):
    assert tuple(premios.umbrales(zona).values()) == TABLA[zona]
    assert tuple(premios.umbrales(zona)) == premios.CLAVES


def test_mascotas_cubren_las_zonas():
    assert set(premios.MASCOTAS) == {*PAISES, "baja_california"}   # the ordered trips have their pets too
    assert set(PAISES) == set(TABLA)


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
    assert premios.siguiente("yucatan", 0) == {"clave": "baile1", "falta_km": 30}
    assert premios.siguiente("yucatan", 30) == {"clave": "baile2", "falta_km": 157}
    assert premios.siguiente("yucatan", 559.5) == {"clave": "mascota", "falta_km": 0.5}
    assert premios.siguiente("yucatan", 560) is None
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
    for zona in ("camino_primitivo", "yucatan", "holanda"):
        assert premios.puntos_para(zona) == {"baile1": 1, "baile2": 2, "baile3": 3, "mascota": 4}


def test_puntos_region_misma_regla_con_cualquier_numero_de_rutas(monkeypatch):
    for n in (4, 7, 10):
        rutas = [{"id": f"r{i}"} for i in range(n)]
        monkeypatch.setattr(premios, "cargar", lambda z: {"tipo": "region", "rutas": rutas, "grupo": [], "puntos": []})
        assert tuple(premios.puntos_para("x").values()) == (1, 2, 3, 4)
        assert premios.debidos("x", 0) == []
        assert premios.debidos("x", 1) == ["baile1"]
        assert premios.debidos("x", 4) == list(premios.CLAVES)


def test_debidos_camino():
    assert premios.debidos("camino_primitivo", 2) == ["baile1", "baile2"]
    assert premios.debidos("camino_primitivo", 4) == list(premios.CLAVES)
