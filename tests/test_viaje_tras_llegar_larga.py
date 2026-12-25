"""Sim6 B: after an arrival the recommendation is the LONGEST pending route the real pace finishes in SEMANAS_META weeks, and the automatic start
picks the same route the screen recommends (it used to take the shortest one: a fast group that finished Fisterra got Salas)."""
from datetime import date

import pytest

from dashboard import viaje as v
from web import viaje_estado, viaje_grupo
from web.viaje import SEMANAS_META
from test_viaje_sello_de_paso import CAMINO
from test_web_viaje_grupo import Mundo

RUTAS = [{"id": "a", "km": 47.0}, {"id": "b", "km": 94.0}, {"id": "c", "km": 131.0}, {"id": "d", "km": 212.0}, {"id": "e", "km": 300.0}]


def test_the_longest_that_fits_the_real_pace():
    assert v.mas_larga_que_cabe(RUTAS, 100.0, SEMANAS_META) == "e"   # 300 km = 3 weeks
    assert v.mas_larga_que_cabe(RUTAS, 40.0, SEMANAS_META) == "d"   # 212 / 40 = 5.3 weeks; 300 would take 7.5
    assert v.mas_larga_que_cabe(RUTAS, 20.0, SEMANAS_META) == "b"   # 94 / 20 = 4.7; 131 would take 6.55
    assert v.mas_larga_que_cabe(RUTAS, 5.0, SEMANAS_META) == "a"   # a walking family: nothing fits, the shortest
    assert v.mas_larga_que_cabe(RUTAS, 0.0, SEMANAS_META) is None   # no pace data: the caller keeps today's rule


def test_auto_start_after_a_long_route_takes_the_longest_that_fits_not_the_shortest():
    todas = lambda pais: RUTAS   # noqa: E731
    assert viaje_estado.proxima_ruta("x", todas, set(), 40.0, 0.0, corta=True, ritmo_real=100.0) == ("x", "e")
    assert viaje_estado.proxima_ruta("x", todas, set(), 40.0, 0.0, corta=True, ritmo_real=5.0) == ("x", "a")   # slow: the shortest as today
    assert viaje_estado.proxima_ruta("x", todas, set(), 40.0, 0.0, corta=True) == ("x", "a")   # no pace data: as today


def test_group_screen_and_auto_start_agree_after_fisterra(web_ctx):
    m = Mundo(web_ctx)
    m.elegir("fisterra", pais=CAMINO)
    for dia in (21, 22, 23, 24):
        m.corre("Ana", dia, 100.0)   # 400 km in four days: a fast group (100 km a week over the last 28 days)
    m.dia(24)
    r = m.ver().json()
    assert r["estado"] == "llego"
    pedida = [f["id"] for f in r["rutas"] if f["recomendada"]]
    assert pedida == ["santiago"]   # the longest pending (3 people x 100 km) that 100 km a week finishes in 3 weeks
    m.dia(29)
    with m.ctx.sesiones() as db:
        assert viaje_grupo.auto_iniciar(db, m.gid, date(2026, 11, 29))
    assert m.ver().json()["ruta"]["id"] == pedida[0]


def _pedido(unidad="km"):
    from types import SimpleNamespace
    return SimpleNamespace(state=SimpleNamespace(idioma="es", unidad=unidad))


def _linea(ritmo, g=False, unidad="km", hechas=frozenset({"fisterra"})):
    import viaje as datos_viaje
    from web.viaje import texto_algo_mas_largo
    rutas_en = lambda p: datos_viaje.cargar(p)["rutas"]   # noqa: E731
    pendientes = [r for r in rutas_en(CAMINO) if r["id"] not in hechas]
    recomendada = v.mas_larga_que_cabe(pendientes, ritmo, SEMANAS_META)
    return recomendada, texto_algo_mas_largo(_pedido(unidad), CAMINO, rutas_en, set(hechas), pendientes, recomendada,
                                              {"id": "fisterra", "km": 400.0}, ritmo, g)


def test_a_line_points_to_a_longer_route_of_another_zone_when_the_zone_only_has_much_shorter_ones():
    recomendada, linea = _linea(34.0)   # fits 204 km: in Camino only Grandas (131); Yucatan's 200 km round trip also fits and is half of Fisterra
    assert recomendada == "grandas"
    assert linea == "¿Quieres algo más largo? Vuelta a la península, 200 km, en Yucatán"
    assert "200" in linea and _linea(34.0, g=True)[1].startswith("¿Quieren algo más largo?")
    assert "124.3 mi" in _linea(34.0, unidad="mi")[1]   # in the person's units
    assert _linea(5.0)[1] is None and _linea(0.0)[1] is None   # a slow group (nothing longer fits) or no pace data: no line
    assert _linea(50.0)[1] is None   # the zone already has a long one (Lugo 212 >= half of Fisterra)


def test_after_an_arrival_anyone_in_the_group_may_pick_a_route_of_another_zone(web_ctx):
    """The text «Elijan la siguiente ruta» is true: with no active route a plain member (not the admin) can start a route, in another zone too."""
    m = Mundo(web_ctx)
    m.elegir("progreso")
    m.corre("Ana", 21, 100.0)   # 3 people x 30 km = 90 km
    m.dia(22)
    assert m.ver("Beto").json()["estado"] == "llego"
    r = m.elegir("keukenhof", quien="Beto", pais="holanda")
    assert r.status_code == 200 and r.json()["ruta"]["id"] == "keukenhof"
