"""Fixes found by the simulation baja1 (HALLAZGOS_baja1.md): BJ-1 .. BJ-12. One test per finding that was a real bug."""
import pytest
import sqlalchemy as sa

from web import viajes_en_orden
from test_viaje_etapas_grupo import ZONA, api, empezar
from test_web_viaje_grupo import Mundo


@pytest.fixture
def m(web_ctx):
    mundo = Mundo(web_ctx)
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "grupo", mundo.gid, True)
    return mundo


@pytest.mark.parametrize("personal", [True, False])
def test_bj1_group_card_with_a_baja_trip_does_not_fail_for_switch_on_or_off(m, web_ctx, personal):
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", m.ids["Beto"], personal)
    empezar(m)
    m.corre("Ana", 21, 120)
    m.dia(21)
    for quien in ("Ana", "Beto"):
        r = m.cl[quien].get(f"/api/grupos/{m.gid}")
        assert r.status_code == 200, r.text
        assert r.json()["miembros"]


def _data(m, quien):
    return m.cl[quien].get("/data.json").json()["ui"]


def test_bj2_the_group_tab_stays_when_the_person_has_a_personal_baja_trip(m, web_ctx):
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", m.ids["Beto"], True)
    empezar(m)
    cl = m.cl["Beto"]
    from test_web_viaje_grupo import csrf_de
    r = cl.post("/api/viaje/elegir", data={"csrf": csrf_de(cl.get("/grupos/nuevo").text), "pais": ZONA, "ruta": ""})
    assert r.status_code == 200, r.text
    ui = _data(m, "Beto")
    tipos = [(v["tipo"], v.get("grupo_id")) for v in ui["sencillo"]["viajes"]]
    assert ("grupo", m.gid) in tipos and ("personal", None) in tipos
    assert [g["grupo_id"] for g in ui["viajes_grupo"]] == [m.gid]


def _sellos_de(m, quien, ruta):
    from web.modelos import Sello
    with m.ctx.sesiones() as db:
        return db.scalar(sa.select(sa.func.count()).select_from(Sello).where(
            Sello.usuario_id == m.ids[quien], Sello.ruta == ruta, Sello.clave == f"g{m.gid}"))


def test_bj10_the_km_left_over_from_the_run_that_closed_a_stage_give_the_next_stamp(m):
    empezar(m)
    m.corre("Beto", 20, 108)   # 1 km are missing for the 109 of stage 1
    m.corre("Ana", 21, 6)      # 1 km close it, 5 km are left over for San Quintín
    m.dia(21)
    api(m)
    assert _sellos_de(m, "Ana", "bc_ensenada") == 1
    m.corre("Beto", 24, 187)   # Ana's 5 km + 187 = 192: Ana's leftover is in the stage and so is her stamp
    m.dia(24)
    api(m)
    assert _sellos_de(m, "Beto", "bc_san_quintin") == 1
    assert _sellos_de(m, "Ana", "bc_san_quintin") == 1


def test_bj10_same_with_the_leftover_in_the_last_step_of_the_stage(m):
    empezar(m)
    m.corre("Beto", 20, 108)
    m.corre("Ana", 21, 6)
    m.dia(21)
    api(m)
    m.corre("Beto", 22, 100)
    m.dia(22)
    api(m)
    m.corre("Carla", 24, 87)   # 5 + 100 + 87 = 192 exactly with Ana's leftover
    m.dia(24)
    api(m)
    assert _sellos_de(m, "Ana", "bc_san_quintin") == 1 and _sellos_de(m, "Carla", "bc_san_quintin") == 1


def test_bj10_the_towns_follow_the_same_rule_for_the_leftover(m):
    from web.modelos import PasoLugar, Usuario
    empezar(m)
    m.corre("Beto", 20, 108)
    m.corre("Ana", 21, 6)
    m.dia(21)
    api(m)
    m.corre("Beto", 23, 120)   # the group passes the first town of San Quintín with Ana's 5 km counted in it
    m.dia(23)
    api(m)
    with m.ctx.sesiones() as db:
        lugares = {(db.get(Usuario, p.usuario_id).nombre, p.lugar) for p in db.scalars(
            sa.select(PasoLugar).where(PasoLugar.ruta == "bc_san_quintin", PasoLugar.clave == f"g{m.gid}"))}
    assert ("Ana", "san_vicente") in lugares and ("Beto", "san_vicente") in lugares
