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


def test_bj8_with_the_switch_on_every_trip_is_listed_on_every_screen(m, web_ctx):
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", m.ids["Ana"], True)
    cl = m.cl["Ana"]
    personal = cl.get("/api/viaje").json()
    de_grupo = m.ver("Ana").json()
    ids = [p["id"] for p in personal["paises"]]
    assert ids == ["yucatan", "holanda", "camino_primitivo"]
    assert [p["id"] for p in de_grupo["paises"]] == ids
    assert [x["pais"] for x in personal["orden"]["viajes"]] == [x["pais"] for x in de_grupo["orden"]["viajes"]]


def test_bj6_repeating_keeps_the_goal_progress_and_says_what_is_repeated(web_ctx):
    from test_viaje_etapas import ORDEN, correr, elegir, persona, sembrar_sello, empezar
    uid, cl = persona(web_ctx, "bj6@x.com")
    sembrar_sello(web_ctx, uid, ORDEN[0])
    empezar(web_ctx, uid)
    with web_ctx.sesiones() as db:
        correr(db, uid, "2026-11-26", 38)
    r = elegir(cl, ORDEN[0])   # repeat the first stage; the 38 km stay saved in the second
    trip = r.json()["orden"]["viajes"][0]
    assert trip["ruta_actual"] == ORDEN[0]
    assert trip["repite"]["id"] == ORDEN[0] and trip["repite"]["km_hechos"] == 0.0
    assert trip["siguiente_sello"]["id"] == ORDEN[1] and trip["siguiente_meta"]["nombre"] == "Cataviña"
    assert trip["hoy"]["km"] == pytest.approx(trip["etapas"][0]["km"] + 38, abs=0.2)   # the km done towards the goal: stage 1 whole + 38
    assert trip["hoy"]["orden"]["repite"]["nombre"] == trip["repite"]["nombre"]
    assert trip["hoy"]["orden"]["etapa"]["n"] == 2   # the card is of the stage on the way to the goal
    datos = cl.get("/data.json").json()   # the privacy list lets the repeat through
    assert datos["ui"]["viaje"]["orden"]["repite"]["nombre"] == trip["repite"]["nombre"]


def test_bj6_a_normal_stage_has_no_repeat_and_a_new_lap_is_not_one(web_ctx):
    from test_viaje_etapas import ORDEN, persona, sembrar_sello, empezar
    uid, cl = persona(web_ctx, "bj6b@x.com")
    empezar(web_ctx, uid)
    assert cl.get("/api/viaje").json()["orden"]["viajes"][0]["repite"] is None


def test_bj7_coming_back_says_where_the_trip_was(web_ctx):
    from test_viaje_etapas import ORDEN, correr, elegir, persona, sembrar_sello, empezar
    uid, cl = persona(web_ctx, "bj7@x.com")
    for s in ORDEN[:2]:
        sembrar_sello(web_ctx, uid, s)
    empezar(web_ctx, uid)
    with web_ctx.sesiones() as db:
        correr(db, uid, "2026-11-26", 5)
    assert elegir(cl, "progreso", pais="yucatan").status_code == 200   # another trip: Baja stays where it was
    trip = cl.get("/api/viaje").json()["orden"]["viajes"][0]
    assert trip["activo"] is False
    assert trip["retoma"]["id"] == ORDEN[2] and trip["retoma"]["km_hechos"] == pytest.approx(5, abs=0.1)
    assert trip["retoma"]["km"] == next(e for e in trip["etapas"] if e["id"] == ORDEN[2])["km"] and trip["retoma"]["n"] == 3


def test_bj7_a_trip_never_started_has_no_resume_line(web_ctx):
    from test_viaje_etapas import persona
    uid, cl = persona(web_ctx, "bj7b@x.com")
    assert cl.get("/api/viaje").json()["orden"]["viajes"][0]["retoma"] is None


def test_bj9e_while_you_were_away_never_counts_km_from_before_joining(web_ctx):
    from datetime import date, datetime
    from web.modelos import MiembroGrupo
    from test_sim6_f2_mientras import visita
    m = Mundo(web_ctx)
    m.elegir("campeche")
    visita(web_ctx, m.ids["Carla"], date(2026, 11, 20))
    with web_ctx.sesiones() as db:   # Carla joins on the 24th: the 20 km of Beto on the 22nd were before her
        db.scalar(sa.select(MiembroGrupo).where(MiembroGrupo.usuario_id == m.ids["Carla"])).unido = datetime(2026, 11, 24, 12, 0)
        db.commit()
    m.corre("Beto", 22, 20.0)
    m.dia(27)
    assert "mientras" not in m.cl["Carla"].get("/data.json").json()["ui"]
    m.corre("Beto", 25, 9.0)
    assert m.cl["Carla"].get("/data.json").json()["ui"]["mientras"]["filas"] == ["Los Fieras avanzó 9 km"]


def test_bj3_the_passport_of_a_person_with_the_switch_off_shows_the_baja_stamps_won_with_a_group(m, web_ctx):
    empezar(m)
    m.corre("Carla", 21, 120)   # Carla has the personal switch off
    m.dia(21)
    api(m)
    pas = m.cl["Carla"].get("/api/viaje").json()["pasaporte"]
    baja = next(h for h in pas["hojas"] if h["pais"] == ZONA)
    ganados = [s for s in baja["sellos"] if s["hecho"]]
    assert [s["ruta"] for s in ganados] == ["bc_ensenada"] and pas["total"] == 1
    assert "credencial" in baja   # the album that comes with the sheet
    assert m.cl["Carla"].get("/api/viaje").json().get("orden") is None   # nothing else of Baja shows to her


def test_bj3_without_a_stamp_of_an_ordered_trip_the_switch_off_passport_has_no_baja_sheet(web_ctx):
    from ayudas import listo
    _, cl = listo(web_ctx, "bj3@x.com", con_plan=False)
    assert ZONA not in [h["pais"] for h in cl.get("/api/viaje").json()["pasaporte"]["hojas"]]


def test_bj12_the_arrival_at_a_goal_on_hoy_leads_to_the_trip_page_and_a_stage_does_not(web_ctx):
    from test_viaje_etapas import ORDEN, correr, persona, empezar, sembrar_sello
    uid, cl = persona(web_ctx, "bj12@x.com")
    empezar(web_ctx, uid)
    with web_ctx.sesiones() as db:
        correr(db, uid, "2026-11-25", 37)   # the first stage only (36.3 km alone)
    ll = cl.get("/data.json").json()["ui"]["viaje"]["llegada"]
    assert ll["ruta_id"] == ORDEN[0] and "meta" not in ll and "href_viaje" not in ll
    with web_ctx.sesiones() as db:
        correr(db, uid, "2026-11-25", 130)   # stages 2 and 3: the goal of the first piece
    ll = cl.get("/data.json").json()["ui"]["viaje"]["llegada"]
    assert ll["ruta_id"] == ORDEN[2] and ll["meta"] is True and ll["href_viaje"] == "#viaje/mio"
