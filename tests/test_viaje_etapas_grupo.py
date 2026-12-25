"""B2 (docs/PLAN_VIAJES_EN_ORDEN.md): Baja California for a group, backend. The person's part is `test_viaje_etapas.py`."""
from datetime import date

import pytest
import sqlalchemy as sa

from viaje import orden
from web import viaje_estado, viaje_etapas, viaje_grupo, viajes_en_orden
from web.modelos import ChatMensaje, MiembroGrupo, PasoLugar, Sello, Usuario, Viaje, ViajeTramo
from test_web_viaje_grupo import Mundo

ZONA = "baja_california"
ORDEN = orden.stage_ids(ZONA)
EQUIPO = {s["id"]: s["km"] for s in orden.load(ZONA)["stages"]}


@pytest.fixture
def m(web_ctx):
    mundo = Mundo(web_ctx)
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "grupo", mundo.gid, True)
    return mundo


def api(m, quien="Ana"):
    return m.ver(quien).json()


def etapa(m, sid, quien="Ana"):
    return next(e for e in api(m, quien)["orden"]["viajes"][0]["etapas"] if e["id"] == sid)


def viaje(m):
    with m.ctx.sesiones() as db:
        v = db.scalar(sa.select(Viaje).where(Viaje.grupo_id == m.gid))
        return None if v is None else (v.pais, v.ruta, v.abandonado)


def sellos(m):
    with m.ctx.sesiones() as db:
        return sorted((db.get(Usuario, s.usuario_id).nombre, s.ruta, s.clave, s.idas) for s in db.scalars(sa.select(Sello).where(Sello.clave == f"g{m.gid}")))


def revisar(m):
    with m.ctx.sesiones() as db:
        viaje_grupo.revisar(db, m.gid, date(2026, 11, 20))


def empezar(m, ruta="", quien="Ana"):
    r = m.elegir(ruta, quien, pais=ZONA)
    assert r.status_code == 200, r.text
    return r.json()


# ---- Switch, length and state ----
def test_the_switch_off_hides_the_trip_and_nothing_starts(m, web_ctx):
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "grupo", m.gid, False)
    antes = m.ver().text
    r = m.elegir("bc_ensenada", pais=ZONA)
    assert r.status_code == 400 and r.json() == {"error": "ruta"} and viaje(m) is None
    assert m.ver().text == antes and "orden" not in m.ver().json() and "bc_" not in antes and "baja_california" not in antes


def test_start_with_the_team_length_whatever_the_size_and_the_json(m):
    cuerpo = empezar(m)
    estado = cuerpo["orden"]["viajes"][0]
    primera = estado["etapas"][0]
    assert estado["activo"] and estado["ruta_actual"] == "bc_ensenada" and primera["km"] == 109.0 and primera["km_equipo"] == 109   # 3 people: not 327
    assert primera["estado"] == "en_curso" and estado["puede_elegir"] is True and estado["siguiente_sello"] == {"id": "bc_ensenada", "nombre": "Tijuana a Ensenada", "faltan": 109.0}
    assert estado["siguiente_meta"]["id"] == "bc_catavina" and [x["km"] for x in estado["miembros"]] == [0.0] * 3   # nobody has run yet
    assert cuerpo["estado"] == "sin_empezar"   # the rest of the answer is a group with no trip
    m.corre("Ana", 21, 10)
    m.dia(21)
    mi = {x["nombre"]: x for x in api(m, "Beto")["orden"]["viajes"][0]["miembros"]}
    assert mi["Ana P"]["km"] == 10.0 and mi["Ana P"]["yo"] is False
    with m.ctx.sesiones() as db:
        assert {t.km_ruta for t in db.scalars(sa.select(ViajeTramo))} == {109.0}


def test_a_group_of_one_keeps_the_team_length_also_in_the_next_stage(web_ctx):
    solo = Mundo(web_ctx, nombres=("Ana",))
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "grupo", solo.gid, True)
    empezar(solo)
    solo.corre("Ana", 21, 120)
    revisar(solo)
    with web_ctx.sesiones() as db:
        abierto = db.scalar(sa.select(ViajeTramo).where(ViajeTramo.cerrado.is_(False)))
        assert abierto.ruta == "bc_san_quintin" and abierto.km_ruta == 192.0


def test_joining_does_not_grow_the_stage(m, web_ctx):
    empezar(m)
    with web_ctx.sesiones() as db:
        m.nuevo(db, "Dani", unir=True)
        db.commit()
        viaje_grupo.entra(db, m.gid, m.ids["Dani"], date(2026, 11, 20), nuevo=True)
        db.commit()
        assert {t.km_ruta for t in db.scalars(sa.select(ViajeTramo))} == {109.0}
        assert db.scalar(sa.select(sa.func.count()).select_from(ChatMensaje).where(ChatMensaje.grupo_id == m.gid)) == 0   # no «crece» line


# ---- Arrivals ----
def test_arrival_stamps_only_who_put_km_opens_the_next_stage_and_writes_one_line(m):
    empezar(m)
    m.corre("Ana", 21, 70)
    m.corre("Beto", 22, 50)   # 120 together: crosses 109
    m.dia(22)
    cuerpo = api(m)
    assert sellos(m) == [("Ana", "bc_ensenada", f"g{m.gid}", 1), ("Beto", "bc_ensenada", f"g{m.gid}", 1)]   # Carla did 0 km
    estado = cuerpo["orden"]["viajes"][0]
    assert estado["ruta_actual"] == "bc_san_quintin" and estado["etapas"][0]["hecha"] and estado["ultima_llegada"]["id"] == "bc_ensenada"
    assert estado["etapas"][1]["km_hechos"] == pytest.approx(11.0, abs=0.1)   # Beto's km after the cut carry into the next stage
    with m.ctx.sesiones() as db:
        lineas = [(c.tipo, c.dato.get("tipo")) for c in db.scalars(sa.select(ChatMensaje).where(ChatMensaje.grupo_id == m.gid))]
        assert lineas == [("auto", "llegada")]   # one line, none about choosing a route
        v = db.scalar(sa.select(Viaje))
        assert v.llegada == date(2026, 11, 22) and all(t.terminado for t in db.scalars(sa.select(ViajeTramo).where(ViajeTramo.ruta == "bc_ensenada")))
        nuevos = list(db.scalars(sa.select(ViajeTramo).where(ViajeTramo.ruta == "bc_san_quintin")))
        assert len(nuevos) == 3 and all(t.auto_inicio and t.km_ruta == 192.0 for t in nuevos)   # the three members (Carla too)
    revisar(m)
    assert len(sellos(m)) == 2   # idempotent


def test_one_activity_crosses_two_stages_each_stamped_and_with_its_line(m):
    empezar(m)
    m.corre("Ana", 21, 109 + 192 + 10)
    m.dia(21)
    estado = api(m)["orden"]["viajes"][0]
    assert [s[1] for s in sellos(m)] == ["bc_ensenada", "bc_san_quintin"] and estado["ruta_actual"] == "bc_catavina"
    assert estado["etapas"][2]["km_hechos"] == pytest.approx(10.0, abs=0.1) and estado["llego_meta"] is False
    with m.ctx.sesiones() as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(ChatMensaje).where(ChatMensaje.tipo == "auto")) == 2
        assert {p.ruta for p in db.scalars(sa.select(PasoLugar))} == {"bc_ensenada", "bc_san_quintin"}


def test_done_for_a_group_is_only_what_that_group_did(m):
    with m.ctx.sesiones() as db:
        db.add(Sello(usuario_id=m.ids["Ana"], pais=ZONA, ruta="bc_ensenada", clave="p", fecha=date(2026, 10, 1), idas=1))   # alone, before
        db.commit()
    empezar(m)
    assert etapa(m, "bc_ensenada")["hecha"] is False and api(m)["orden"]["viajes"][0]["etapas"][1]["accion"] == "locked"


def test_a_closed_stage_is_refused_naming_the_one_to_finish(m):
    r = m.elegir("bc_catavina", pais=ZONA)
    assert r.status_code == 400 and r.json()["error"] == "etapa_cerrada" and r.json()["terminar"]["id"] == "bc_san_quintin" and viaje(m) is None


# ---- Who chooses ----
def test_who_may_choose_after_an_arrival_and_how_the_km_carry_in_the_first_days(m):
    empezar(m)
    m.corre("Ana", 21, 109 + 30)
    m.dia(21)
    assert etapa(m, "bc_san_quintin")["estado"] == "en_curso" and api(m, "Beto")["orden"]["viajes"][0]["puede_elegir"] is True   # started by the system
    assert m.elegir("bc_ensenada", "Beto", pais=ZONA).status_code == 200   # repeating the first: any member, the 30 km move there
    assert viaje(m)[1] == "bc_ensenada"
    estado = api(m)["orden"]["viajes"][0]
    assert estado["etapas"][0]["km_hechos"] == pytest.approx(30.0, abs=0.1) and estado["etapas"][1]["km_hechos"] == 0.0
    assert api(m, "Carla")["orden"]["viajes"][0]["puede_elegir"] is False   # a stage somebody chose: the admin
    assert m.elegir("bc_san_quintin", "Carla", pais=ZONA).status_code == 403
    assert m.elegir("bc_san_quintin", "Ana", pais=ZONA).status_code == 200


def test_after_the_first_days_only_the_admin_changes_and_the_km_stay(m):
    empezar(m)
    m.corre("Ana", 21, 109 + 30)
    m.dia(21)
    api(m)
    m.dia(30)   # 9 days later
    assert api(m, "Beto")["orden"]["viajes"][0]["puede_elegir"] is False and m.elegir("bc_ensenada", "Beto", pais=ZONA).status_code == 403
    assert m.elegir("bc_ensenada", "Ana", pais=ZONA).status_code == 200
    assert etapa(m, "bc_san_quintin")["estado"] == "a_medias" and etapa(m, "bc_san_quintin")["km_hechos"] == pytest.approx(30.0, abs=0.1)   # kept aside


# ---- Stamp and towns ----
def test_the_stamp_asks_membership_and_an_activity_counted_in_the_stage(m, web_ctx):
    empezar(m)
    m.corre("Ana", 21, 60)
    m.corre("Beto", 21, 30)
    with web_ctx.sesiones() as db:
        beto = db.scalar(sa.select(MiembroGrupo).where(MiembroGrupo.usuario_id == m.ids["Beto"]))
        beto.pausado = True   # paused sharing AFTER contributing: still gets it
        m.nuevo(db, "Dani", unir=True)
        db.commit()
        viaje_grupo.entra(db, m.gid, m.ids["Dani"], date(2026, 11, 21), nuevo=True)   # joins mid-stage and does nothing
        db.commit()
    m.corre("Ana", 22, 40)
    m.dia(22)
    api(m)
    assert [s[:3] for s in sellos(m)] == [("Ana", "bc_ensenada", f"g{m.gid}"), ("Beto", "bc_ensenada", f"g{m.gid}")]   # not Carla, not Dani
    with web_ctx.sesiones() as db:
        quienes = {p.usuario_id for p in db.scalars(sa.select(PasoLugar).where(PasoLugar.ruta == "bc_ensenada", PasoLugar.lugar == "ensenada"))}
        assert quienes == {m.ids["Ana"], m.ids["Beto"]}   # the towns ask the same


def test_somebody_who_left_gets_nothing_and_somebody_who_comes_back_counts_from_then(m, web_ctx):
    empezar(m)
    m.corre("Carla", 21, 20)
    with web_ctx.sesiones() as db:
        viaje_grupo.cierra(db, m.gid, m.ids["Carla"])
        db.execute(sa.delete(MiembroGrupo).where(MiembroGrupo.usuario_id == m.ids["Carla"]))
        db.commit()
    m.corre("Ana", 21, 100)
    m.dia(21)
    api(m)
    assert [s[0] for s in sellos(m)] == ["Ana"]   # Carla's 20 km count for the group (the stage is done) but she is not in it
    assert etapa(m, "bc_ensenada")["hecha"]


# ---- The member's own trip ----
def test_the_group_finishing_the_stage_a_member_did_alone_moves_their_km_to_the_next(m, web_ctx):
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", m.ids["Beto"], True)
        usuario = db.get(Usuario, m.ids["Beto"])
        viaje_etapas.elegir(db, usuario, ZONA, "bc_ensenada", date(2026, 11, 20), "correr")
    m.corre("Beto", 21, 12)   # 12 km of his own stage (36.3 km alone)
    empezar(m)
    m.corre("Ana", 21, 100)
    m.dia(21)
    api(m)   # the group arrives (Beto's 12 km count in it)
    assert ("Beto", "bc_ensenada", f"g{m.gid}", 1) in sellos(m)
    for dia in (24, 28):   # days later, he opens the app: once, and again
        with web_ctx.sesiones() as db:
            usuario = db.get(Usuario, m.ids["Beto"])
            viaje_estado.revisar(db, usuario, date(2026, 11, dia))
            tramos = list(db.scalars(sa.select(ViajeTramo).where(ViajeTramo.usuario_id == m.ids["Beto"], ViajeTramo.viaje_id == usuario.viaje_id
                                                                 if hasattr(usuario, "viaje_id") else sa.true()).order_by(ViajeTramo.id)))
            personales = [t for t in tramos if t.viaje_id == db.scalar(sa.select(Viaje.id).where(Viaje.usuario_id == m.ids["Beto"]))]
            assert [t.ruta for t in personales] == ["bc_ensenada", "bc_san_quintin"] and personales[0].km_fijo == 0.0 and personales[0].cerrado
            assert viaje_estado.viaje_de(db, usuario).ruta == "bc_san_quintin"
            assert viaje_estado._km_del_tramo(db, usuario, personales[1]) == pytest.approx(12.0, abs=0.01)   # his km passed on
    with web_ctx.sesiones() as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(Sello).where(Sello.usuario_id == m.ids["Beto"], Sello.clave == "p")) == 0


def test_a_member_with_the_personal_switch_off_sees_the_group_trip_and_keeps_their_own_untouched(m, web_ctx):
    empezar(m)
    m.corre("Carla", 21, 120)
    m.dia(21)
    cuerpo = api(m, "Carla")   # Carla has the personal switch off
    assert cuerpo["orden"]["viajes"][0]["etapas"][0]["hecha"] and ("Carla", "bc_ensenada", f"g{m.gid}", 1) in sellos(m)
    with web_ctx.sesiones() as db:
        assert db.scalar(sa.select(Viaje).where(Viaje.usuario_id == m.ids["Carla"])) is None   # no personal trip appeared
    assert m.cl["Carla"].get("/api/viaje").json().get("orden") is None
    # the celebration reaches her through the group's switch
    from web import viaje_llegada
    with web_ctx.sesiones() as db:
        assert viaje_llegada.de(db, m.ids["Carla"], f"g{m.gid}", date(2026, 11, 21))["ruta_id"] == "bc_ensenada"


def test_a_person_with_the_switch_on_in_a_group_with_it_off_has_the_old_group_trip(m, web_ctx):
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "grupo", m.gid, False)
        viajes_en_orden.poner(db, "persona", m.ids["Ana"], True)
    assert m.elegir("progreso", pais="yucatan").status_code == 200
    cuerpo = api(m)
    assert cuerpo["estado"] == "en_camino" and "orden" not in cuerpo
    assert m.cl["Ana"].get("/api/viaje").json()["orden"]["viajes"][0]["activo"] is False


# ---- Switch off and on, leaving, deleting ----
def test_group_switch_off_in_the_middle_of_a_stage_and_on_again_loses_nothing(m, web_ctx):
    empezar(m)
    m.corre("Ana", 21, 109 + 25)
    m.dia(21)
    api(m)
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "grupo", m.gid, False)
    cuerpo = api(m)
    propios = [s["ruta"] for h in cuerpo.pop("pasaporte")["hojas"] for s in h["sellos"] if h["pais"] == "baja_california"]
    assert propios == ["bc_ensenada"]   # the passport keeps the stamp won with the group, and nothing else of Baja
    assert "orden" not in cuerpo and cuerpo["estado"] == "sin_ruta" and "bc_" not in str(cuerpo) and "Ensenada" not in str(cuerpo)
    assert viaje(m) == ("yucatan", None, True) and [s[1] for s in sellos(m)] == ["bc_ensenada"]
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "grupo", m.gid, True)
    estado = api(m)["orden"]["viajes"][0]
    assert estado["activo"] is False and estado["etapas"][0]["hecha"] and estado["etapas"][1]["estado"] == "a_medias"
    assert estado["etapas"][1]["km_hechos"] == pytest.approx(25.0, abs=0.1)
    assert m.elegir("", pais=ZONA).status_code == 200 and viaje(m)[1] == "bc_san_quintin" and etapa(m, "bc_san_quintin")["km_hechos"] == pytest.approx(25.0, abs=0.1)


def test_leaving_a_baja_trip_for_another_keeps_the_stage_and_back_resumes_it(m):
    empezar(m)
    m.corre("Ana", 21, 40)
    m.dia(21)
    assert m.elegir("progreso", pais="yucatan").status_code == 200 and viaje(m)[0] == "yucatan"
    assert m.ver().json()["estado"] == "en_camino"
    assert m.elegir("", pais=ZONA).status_code == 200
    assert etapa(m, "bc_ensenada")["estado"] == "en_curso" and etapa(m, "bc_ensenada")["km_hechos"] == pytest.approx(40.0, abs=0.2)


def test_group_deletion_keeps_the_stamps(m, web_ctx):
    empezar(m)
    m.corre("Ana", 21, 120)
    m.dia(21)
    api(m)
    with web_ctx.sesiones() as db:
        viaje_grupo.borrar(db, m.gid)
        db.commit()
        assert db.scalar(sa.select(sa.func.count()).select_from(ViajeTramo)) == 0 and db.scalar(sa.select(Viaje).where(Viaje.grupo_id == m.gid)) is None
        assert db.scalar(sa.select(sa.func.count()).select_from(Sello)) == 1
