"""Route rules every zone must pass (docs/PLAN_RUTAS_CAMINATA.md): length caps, region/camino shape and a simple pace simulator."""
import pytest

from viaje import PAISES, cargar

MAX_PERSONAL, MAX_GRUPO = 400, 600
CORRE, CAMINA = 15.0, 4.0   # km per week per person
LARGAS = {"vuelta", "vuelta_holanda"}   # group routes above the cap until R2 shortens them


def _distintas(zona):
    d = cargar(zona)
    return {r["id"]: r for r in d["rutas"] + d["grupo"]}


def _ids(r):
    return [p["id"] for p in r["paradas"]]


@pytest.mark.parametrize("zona", PAISES)
def test_topes_de_km(zona, request):
    d = cargar(zona)
    assert all(r["km"] <= MAX_PERSONAL for r in d["rutas"]), [r["id"] for r in d["rutas"] if r["km"] > MAX_PERSONAL]
    pasan = [r["id"] for r in d["grupo"] if r["km"] > MAX_GRUPO]
    if pasan and set(pasan) <= LARGAS:
        request.applymarker(pytest.mark.xfail(strict=True, reason="until R2: group route above 600 km"))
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


def _semanas_a_mascota(zona, km_semana, factor):
    """Weeks for a group (km_semana already summed) to finish the routes the pet needs, shortest first.
    Walking uses the 1/4 version: route km x factor."""
    from dashboard import premios
    pide = premios.puntos_para(zona)["mascota"]
    d = cargar(zona)
    if d["tipo"] == "camino":
        # the pet is the 4th point: the shortest route that reaches it
        ultimo = d["puntos"][pide - 1]
        corto = min((r for r in _distintas(zona).values() if ultimo in _ids(r)), key=lambda r: r["km"])
        return corto["km"] * factor / km_semana
    km = sum(r["km"] * factor for r in _rutas_que_cuentan(zona)[:pide])
    return km / km_semana


CASOS = [(z, perfil) for z in PAISES for perfil in ("corre", "camina")]


@pytest.mark.parametrize("zona,perfil", CASOS)
def test_mascota_grupo_de_3(zona, perfil):
    km_semana, factor = (3 * CORRE, 1.0) if perfil == "corre" else (3 * CAMINA, 0.25)
    semanas = _semanas_a_mascota(zona, km_semana, factor)
    assert 6 <= semanas <= 16, (zona, perfil, round(semanas, 1))


@pytest.mark.parametrize("zona", PAISES)
def test_mascota_corriendo_solo(zona):
    semanas = _semanas_a_mascota(zona, CORRE, 1.0)
    assert semanas <= 35, (zona, round(semanas, 1))
