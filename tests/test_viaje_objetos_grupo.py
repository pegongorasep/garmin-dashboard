"""Lo que llevan los monitos de un viaje de grupo: lo de la última ciudad que cruzó el grupo en ese viaje, nada del viaje personal."""
import pytest

from dashboard import validar
from test_web_viaje_grupo import Mundo
from test_web_viaje_grupo_hoy import hoy


@pytest.fixture
def m(web_ctx):
    return Mundo(web_ctx)


def monitos(m):
    return m.cl["Ana"].get(f"/api/grupos/{m.gid}").json()["monitos"]


def test_todos_llevan_lo_de_la_ultima_ciudad_que_cruzo_el_grupo(m):
    assert m.elegir("maastricht", pais="holanda").status_code == 200   # Róterdam km 25
    m.corre("Ana", 21, 20.0)
    assert "paso" not in hoy(m)[0] and "paso" not in m.ver().json() and all("paso" not in x for x in monitos(m))
    m.corre("Beto", 22, 8.0)   # juntos 28: cruzan Róterdam
    [t] = hoy(m, "Carla")
    assert t["paso"]["objeto"] == "cubo" and set(t["paso"]) == {"objeto", "donde", "dato"}
    assert not any("viajes_grupo" in x for x in validar.problemas({"ui": {"viajes_grupo": [t]}}))
    assert m.ver("Carla").json()["paso"]["objeto"] == "cubo"
    assert [x["paso"] for x in monitos(m)] == [{"objeto": "cubo", "donde": "mano"}] * 3


def test_validar_rechaza_un_paso_raro_en_la_tarjeta_de_grupo(m):
    m.elegir("maastricht", pais="holanda")
    m.corre("Ana", 21, 30.0)
    [t] = hoy(m)
    for malo in ({**t, "paso": {**t["paso"], "lugar": "rotterdam"}}, {**t, "estado": "llego"}):
        assert any("viajes_grupo" in x for x in validar.problemas({"ui": {"viajes_grupo": [malo]}}))
