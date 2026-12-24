"""Route rules every zone must pass (docs/PLAN_RUTAS_CAMINATA.md): length caps, region/camino shape and a simple pace simulator."""
import pytest

from viaje import PAISES, cargar

MAX_PERSONAL, MAX_GRUPO_POR_PERSONA = 400, 120   # a group trip is km per person x people (docs/PLAN_NIVELES_RUTAS.md)
CORRE, CAMINA = 15.0, 4.0   # km per week per person


def _distintas(zona):
    d = cargar(zona)
    return {r["id"]: r for r in d["rutas"] + d["grupo"]}


def _ids(r):
    return [p["id"] for p in r["paradas"]]


@pytest.mark.parametrize("zona", PAISES)
def test_topes_de_km(zona):
    d = cargar(zona)
    assert all(r["km"] <= MAX_PERSONAL for r in d["rutas"]), [r["id"] for r in d["rutas"] if r["km"] > MAX_PERSONAL]
    pasan = [r["id"] for r in d["grupo"] if r["km"] > MAX_GRUPO_POR_PERSONA]
    assert not pasan


@pytest.mark.parametrize("zona", PAISES)
def test_forma_de_la_zona(zona):
    d = cargar(zona)
    rutas = list(_distintas(zona).values())
    if d["tipo"] == "region":
        assert len(rutas) >= 4
    elif d["tipo"] == "camino":
        mas_larga = _ids(max(rutas, key=lambda r: r["km"]))
        for r in rutas:
            assert r["paradas"][0]["km"] > 0
            assert _ids(r) == mas_larga[:len(r["paradas"])], r["id"]   # same start (`inicio`) and same road
        puntos = d["puntos"]
        assert len(puntos) >= 2 and all(p in mas_larga for p in puntos)
        assert [mas_larga.index(p) for p in puntos] == sorted(mas_larga.index(p) for p in puntos)
        assert len(set(puntos)) == len(puntos)
    else:
        pytest.skip("secciones: no zone yet")


def _semanas(km_ruta: float, km_semana: float) -> float:
    return km_ruta / km_semana


def _rutas_que_cuentan(zona):
    return sorted(_distintas(zona).values(), key=lambda r: r["km"])


@pytest.mark.parametrize("zona", PAISES)
def test_baile1_solo_corriendo(zona):
    primera = _rutas_que_cuentan(zona)[0]
    assert _semanas(primera["km"], CORRE) <= 3.5, primera["id"]


def _km_viaje(zona, ruta_id, personas, caminar):
    """What the trip measures: the personal route alone; with a group, the group route's km per person x people (walking: the walking one)."""
    d = cargar(zona)
    lista = d[("grupo" if personas > 1 else "rutas") + ("_caminata" if caminar else "")]
    ruta = next(r for r in lista if datos_base(r["id"]) == ruta_id)
    return ruta["km"] * (personas if personas > 1 else 1)


def datos_base(ruta_id):
    return ruta_id.removesuffix("__caminata")


def _semanas_a_mascota(zona, personas, km_semana, caminar=False):
    """Weeks for `personas` (km_semana already summed) to finish the routes the pet needs, shortest first (a group: its trips measure km per
    person x people; walking: the table of the walking version)."""
    from dashboard import premios
    pide = premios.puntos_para(zona)["mascota"]
    d = cargar(zona)
    if d["tipo"] == "camino":
        # the pet is the 4th point: the shortest route that reaches it
        ultimo = d["puntos"][pide - 1]
        corto = min((r for r in _distintas(zona).values() if ultimo in _ids(r)), key=lambda r: r["km"])
        return _km_viaje(zona, corto["id"], personas, caminar) / km_semana
    ids = [r["id"] for r in _rutas_que_cuentan(zona)[:pide]]
    return sum(_km_viaje(zona, i, personas, caminar) for i in ids) / km_semana


CASOS = [(z, perfil) for z in PAISES for perfil in ("corre", "camina")]


@pytest.mark.parametrize("zona,perfil", CASOS)
def test_mascota_grupo_de_3(zona, perfil):
    semanas = _semanas_a_mascota(zona, 3, 3 * (CORRE if perfil == "corre" else CAMINA), caminar=perfil == "camina")
    assert 6 <= semanas <= 16, (zona, perfil, round(semanas, 1))


@pytest.mark.parametrize("zona", PAISES)
def test_mascota_corriendo_solo(zona):
    semanas = _semanas_a_mascota(zona, 1, CORRE)
    assert semanas <= 35, (zona, round(semanas, 1))
