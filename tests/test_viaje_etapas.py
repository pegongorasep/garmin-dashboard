"""B2 (docs/PLAN_VIAJES_EN_ORDEN.md): Baja California for a person, backend. The order rule has its own tests (`test_etapas.py`); here the database."""
from datetime import date, timedelta

import pytest
import sqlalchemy as sa

import viaje as datos_viaje
from dashboard.etapas import stage_km
from viaje import orden
from web import cuenta, fusion, viaje_estado, viaje_etapas, viaje_llegada, viajes_en_orden
from web.modelos import DatoGarmin, PasoLugar, Sello, Usuario, Viaje, ViajeTramo
from ayudas import listo, csrf_de

ZONA = "baja_california"
ORDEN = orden.stage_ids(ZONA)
EQUIPO = {s["id"]: s["km"] for s in orden.load(ZONA)["stages"]}
D0 = date(2026, 11, 25)   # the day of `listo` (the clock of the tests)


def sola(sid: str, caminando: bool = False) -> float:
    return stage_km(EQUIPO[sid], alone=True, walking=caminando)


_n = [0]


def correr(db, uid, dia, km, tipo="running"):
    _n[0] += 1
    db.add(DatoGarmin(usuario_id=uid, tipo="actividad", clave=f"b2-{_n[0]}",
                      contenido={"id": _n[0], "startTimeLocal": f"{dia}T07:00:00", "activityType": {"typeKey": tipo}, "distance": km * 1000, "duration": 1800}))
    db.commit()


def prender(web_ctx, uid):
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", uid, True)


def persona(web_ctx, correo="b2@x.com", encendido=True):
    uid, cl = listo(web_ctx, correo, con_plan=False)
    if encendido:
        prender(web_ctx, uid)
    return uid, cl


def elegir(cl, ruta="", version="correr", pais=ZONA):
    csrf = csrf_de(cl.get("/ajustes").text)
    return cl.post("/api/viaje/elegir", data={"csrf": csrf, "pais": pais, "ruta": ruta, "version": version})


def sellos(db, uid):
    return {s.ruta: s for s in db.scalars(sa.select(Sello).where(Sello.usuario_id == uid))}


def viaje_de(db, uid):
    return db.scalar(sa.select(Viaje).where(Viaje.usuario_id == uid))


def revisar(web_ctx, uid, hoy=D0):
    with web_ctx.sesiones() as db:
        return viaje_estado.revisar(db, db.get(Usuario, uid), hoy)


def empezar(web_ctx, uid, ruta=None, version="correr", hoy=D0):
    with web_ctx.sesiones() as db:
        return viaje_etapas.elegir(db, db.get(Usuario, uid), ZONA, ruta, hoy, version)


def en_curso(web_ctx, uid):
    with web_ctx.sesiones() as db:
        return viaje_de(db, uid).ruta


def sembrar_sello(web_ctx, uid, ruta, clave="p", idas=1):
    with web_ctx.sesiones() as db:
        db.add(Sello(usuario_id=uid, pais=ZONA, ruta=ruta, clave=clave, fecha=D0 - timedelta(days=30), idas=idas, ultima=D0 - timedelta(days=30)))
        db.commit()


def terminar(web_ctx, uid, dia):
    """One activity that finishes the stage under way (its remaining km plus a bit less than a km)."""
    with web_ctx.sesiones() as db:
        usuario = db.get(Usuario, uid)
        estado = viaje_etapas.estado(db, usuario, viaje_de(db, uid), D0)["viajes"][0]
        falta = next(e for e in estado["etapas"] if e["id"] == estado["ruta_actual"])["faltan"]
        correr(db, uid, dia, falta + 0.05)
    return revisar(web_ctx, uid, dia)


# ---- The state and the first stage ----
def test_the_switch_off_hides_the_trip_for_everyone(web_ctx):
    uid, cl = persona(web_ctx, encendido=False)
    antes = cl.get("/api/viaje").text
    r = elegir(cl, "bc_ensenada")
    assert r.status_code == 400 and r.json() == {"error": "ruta"}
    assert cl.get("/api/viaje").text == antes and "orden" not in cl.get("/api/viaje").json() and "baja_california" not in antes and "bc_" not in antes
    with web_ctx.sesiones() as db:
        assert viaje_de(db, uid) is None


def test_starting_without_a_stage_starts_the_first_and_the_json_has_the_state(web_ctx):
    uid, cl = persona(web_ctx)
    r = elegir(cl)
    assert r.status_code == 200
    estado = r.json()["orden"]["viajes"][0]
    assert estado["pais"] == ZONA and estado["activo"] and estado["version"] == "correr" and estado["ruta_actual"] == "bc_ensenada"
    primera = estado["etapas"][0]
    assert primera["estado"] == "en_curso" and primera["km"] == round(sola("bc_ensenada"), 1) == 36.3 and primera["km_equipo"] == 109
    assert primera["accion"] == "do" and primera["faltan"] == 36.3 and primera["km_hechos"] == 0.0
    assert [p["id"] for p in primera["pueblos"]] == ["rosarito", "ensenada"] and primera["pueblos"][-1]["km"] == 36.3
    assert estado["siguiente_sello"] == {"id": "bc_ensenada", "nombre": "Tijuana a Ensenada", "faltan": 36.3}
    assert estado["siguiente_meta"] == {"id": "bc_catavina", "nombre": "Cataviña", "faltan": round(sum(sola(s) for s in ORDEN[:3]), 1)}
    assert estado["ultima_llegada"] is None and estado["llego_meta"] is False and estado["completo"] is False
    cerrada = estado["etapas"][2]
    assert cerrada["estado"] == "cerrada" and cerrada["accion"] == "locked" and cerrada["terminar_primero"]["id"] == "bc_san_quintin"
    assert [e["meta"] for e in estado["etapas"]].count(True) == 4
    assert estado["etapas"][8]["meta"] is True
    # the legacy part of the answer is the one of a person with no trip
    assert r.json()["estado"] == "sin_empezar"


def test_alone_walking_and_the_english_names(web_ctx):
    uid, cl = persona(web_ctx)
    estado = elegir(cl, "bc_ensenada", "caminar").json()["orden"]["viajes"][0]
    assert estado["version"] == "caminar" and estado["etapas"][0]["km"] == round(sola("bc_ensenada", True), 1) == 18.2
    assert estado["etapas"][1]["km"] == round(sola("bc_san_quintin", True), 1)   # the rest of the stages show the version of the trip
    with web_ctx.sesiones() as db:
        assert viaje_de(db, uid).ruta == "bc_ensenada__caminata"
        t = db.scalar(sa.select(ViajeTramo))
        assert t.km_ruta == pytest.approx(109 / 6) and t.auto_inicio is None and t.sentido == "ida"
    web_ctx.app.state.idioma = "en"


def test_unknown_stage_and_unknown_version(web_ctx):
    uid, cl = persona(web_ctx)
    assert elegir(cl, "bc_nada").status_code == 400
    assert elegir(cl, "bc_ensenada", "volar").status_code == 400
    assert elegir(cl, "yuc_nada", pais="otra").status_code == 400
    with web_ctx.sesiones() as db:
        assert viaje_de(db, uid) is None


# ---- Arrivals ----
def test_arrival_stamps_dates_and_starts_the_next_stage_with_the_leftover(web_ctx):
    uid, cl = persona(web_ctx)
    empezar(web_ctx, uid)
    with web_ctx.sesiones() as db:
        correr(db, uid, "2026-11-26", 40)
    llegada = revisar(web_ctx, uid, date(2026, 11, 27))
    assert llegada["ruta"] == "bc_ensenada" and llegada["fecha"] == date(2026, 11, 26) and llegada["sobrante"] == pytest.approx(40 - sola("bc_ensenada"), abs=1e-3)
    assert llegada["etapas"] == ["bc_ensenada"]
    with web_ctx.sesiones() as db:
        assert viaje_de(db, uid).ruta == "bc_san_quintin" and sellos(db, uid)["bc_ensenada"].ultima == date(2026, 11, 26)
        assert sellos(db, uid)["bc_ensenada"].idas == 1 and sellos(db, uid)["bc_ensenada"].de_paso is None
        abierto = db.scalar(sa.select(ViajeTramo).where(ViajeTramo.cerrado.is_(False)))
        assert abierto.km_ruta == pytest.approx(sola("bc_san_quintin")) and abierto.auto_inicio is True
    estado = cl.get("/api/viaje").json()["orden"]["viajes"][0]
    assert estado["ruta_actual"] == "bc_san_quintin"
    assert estado["etapas"][1]["km_hechos"] == pytest.approx(40 - sola("bc_ensenada"), abs=0.06)
    assert estado["siguiente_sello"]["id"] == "bc_san_quintin" and estado["ultima_llegada"] == {"id": "bc_ensenada", "nombre": "Tijuana a Ensenada", "meta": False}
    assert estado["llego_meta"] is False and estado["etapas"][0]["estado"] == "hecha" and estado["etapas"][0]["veces"] == 1
    assert revisar(web_ctx, uid, date(2026, 11, 28)) is None   # idempotent
    with web_ctx.sesiones() as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(Sello)) == 1


def test_one_activity_crosses_several_stages_each_stamped_dated_and_in_order(web_ctx):
    uid, cl = persona(web_ctx)
    empezar(web_ctx, uid)
    total = sum(sola(s) for s in ORDEN[:3]) + 10   # three stages and 10 km into the fourth
    with web_ctx.sesiones() as db:
        correr(db, uid, "2026-11-26", total)
    llegada = revisar(web_ctx, uid, date(2026, 11, 26))
    assert llegada["etapas"] == ORDEN[:3] and llegada["ruta"] == "bc_catavina"
    with web_ctx.sesiones() as db:
        s = sellos(db, uid)
        assert set(s) == set(ORDEN[:3]) and {x.ultima for x in s.values()} == {date(2026, 11, 26)}
        assert viaje_de(db, uid).ruta == "bc_guerrero_negro"
        tramos = list(db.scalars(sa.select(ViajeTramo).order_by(ViajeTramo.id)))
        assert [t.ruta for t in tramos] == ORDEN[:4] and [t.cerrado for t in tramos] == [True, True, True, False]
        assert sum(t.km_fijo for t in tramos[:3]) == pytest.approx(total - 10, abs=0.002)
    estado = cl.get("/api/viaje").json()["orden"]["viajes"][0]
    assert estado["llego_meta"] is True and estado["ultima_llegada"]["id"] == "bc_catavina" and estado["ultima_llegada"]["meta"] is True
    assert estado["etapas"][3]["km_hechos"] == pytest.approx(10, abs=0.01) and estado["siguiente_meta"]["id"] == "bc_santa_rosalia"
    assert estado["siguiente_meta"]["faltan"] == round(sola("bc_guerrero_negro") - 10 + sola("bc_santa_rosalia"), 1)
    # choosing something confirms it: the offer to follow goes away
    elegir(cl, "bc_guerrero_negro")
    assert cl.get("/api/viaje").json()["orden"]["viajes"][0]["llego_meta"] is False


def test_a_late_synced_activity_dated_before_the_arrival_adds_to_the_next_stage(web_ctx):
    uid, cl = persona(web_ctx)
    empezar(web_ctx, uid)
    with web_ctx.sesiones() as db:
        correr(db, uid, "2026-11-27", 40)
    revisar(web_ctx, uid, date(2026, 11, 28))
    with web_ctx.sesiones() as db:
        correr(db, uid, "2026-11-26", 5)   # arrives later, dated before the arrival
    revisar(web_ctx, uid, date(2026, 11, 29))
    with web_ctx.sesiones() as db:
        assert sellos(db, uid)["bc_ensenada"].ultima == date(2026, 11, 27)
        km = viaje_estado._km_del_tramo(db, db.get(Usuario, uid), db.scalar(sa.select(ViajeTramo).where(ViajeTramo.cerrado.is_(False))))
        assert km == pytest.approx(45 - sola("bc_ensenada"), abs=0.003)


def test_deleting_an_activity_after_an_arrival_keeps_the_stamp(web_ctx):
    uid, cl = persona(web_ctx)
    empezar(web_ctx, uid)
    with web_ctx.sesiones() as db:
        correr(db, uid, "2026-11-26", 40)
    revisar(web_ctx, uid, date(2026, 11, 27))
    with web_ctx.sesiones() as db:
        db.execute(sa.delete(DatoGarmin))
        db.commit()
    assert revisar(web_ctx, uid, date(2026, 11, 28)) is None
    with web_ctx.sesiones() as db:
        assert "bc_ensenada" in sellos(db, uid) and viaje_de(db, uid).ruta == "bc_san_quintin"
        assert viaje_estado._km_del_tramo(db, db.get(Usuario, uid), db.scalar(sa.select(ViajeTramo).where(ViajeTramo.cerrado.is_(False)))) == 0.0


def test_the_arrival_still_reaches_the_celebration_while_the_next_stage_is_under_way(web_ctx):
    uid, cl = persona(web_ctx)
    empezar(web_ctx, uid)
    with web_ctx.sesiones() as db:
        correr(db, uid, "2026-11-25", 40)
    revisar(web_ctx, uid)
    with web_ctx.sesiones() as db:
        llegada = viaje_llegada.de(db, uid, "p", D0)
        assert llegada["ruta_id"] == "bc_ensenada" and llegada["ruta"] == "Tijuana a Ensenada" and llegada["veces"] == 1 and llegada["sentido"] == "ida"
        assert viaje_de(db, uid).ruta == "bc_san_quintin"   # a route is already under way
        viajes_en_orden.poner(db, "persona", uid, False)
        assert viaje_llegada.de(db, uid, "p", D0) is None   # off: nobody sees it


def test_places_are_noted_for_the_stage_under_way_and_the_finished_ones(web_ctx):
    uid, cl = persona(web_ctx)
    empezar(web_ctx, uid)
    with web_ctx.sesiones() as db:
        correr(db, uid, "2026-11-25", 40)
    revisar(web_ctx, uid)
    with web_ctx.sesiones() as db:
        lugares = {(p.ruta, p.lugar) for p in db.scalars(sa.select(PasoLugar).where(PasoLugar.usuario_id == uid))}
        assert {("bc_ensenada", "rosarito"), ("bc_ensenada", "ensenada")} <= lugares
        assert {p.pais for p in db.scalars(sa.select(PasoLugar))} == {ZONA}


# ---- The order: the plan's examples end to end ----
def siguientes(web_ctx, uid, cuantas, dia0=date(2026, 12, 1)):
    vistas = []
    for i in range(cuantas):
        terminar(web_ctx, uid, dia0 + timedelta(days=i))
        vistas.append(en_curso(web_ctx, uid))
    return vistas


def test_example_nothing_done_does_1_then_2(web_ctx):
    uid, _ = persona(web_ctx)
    empezar(web_ctx, uid, "bc_ensenada")
    assert siguientes(web_ctx, uid, 1) == ["bc_san_quintin"]


def test_example_4_done_with_a_group_picks_5_then_6_7_and_1(web_ctx):
    uid, cl = persona(web_ctx)
    sembrar_sello(web_ctx, uid, "bc_guerrero_negro", clave="g7")   # won with a group
    estado = cl.get("/api/viaje").json()["orden"]["viajes"][0]
    abiertas = [e["id"] for e in estado["etapas"] if e["accion"] != "locked"]
    assert abiertas == ["bc_ensenada", "bc_guerrero_negro", "bc_santa_rosalia"]   # the first, the one done and the next one; the rest closed
    empezar(web_ctx, uid, "bc_santa_rosalia")
    assert siguientes(web_ctx, uid, 5) == ["bc_loreto", "bc_cd_constitucion", "bc_la_paz", "bc_los_cabos", "bc_ensenada"]


def test_example_4_done_picks_1_does_2_and_3_and_goes_to_5(web_ctx):
    uid, _ = persona(web_ctx)
    sembrar_sello(web_ctx, uid, "bc_guerrero_negro", clave="g7")
    empezar(web_ctx, uid, "bc_ensenada")
    assert siguientes(web_ctx, uid, 3) == ["bc_san_quintin", "bc_catavina", "bc_santa_rosalia"]


def test_example_1_2_3_done_half_of_4_repeats_2_and_goes_back_to_4_where_it_was(web_ctx):
    uid, cl = persona(web_ctx)
    for s in ORDEN[:3]:
        sembrar_sello(web_ctx, uid, s)
    empezar(web_ctx, uid)   # the stage under way is the first not done: 4
    assert en_curso(web_ctx, uid) == "bc_guerrero_negro"
    with web_ctx.sesiones() as db:
        correr(db, uid, "2026-11-26", 20)
    r = elegir(cl, "bc_san_quintin")   # repeating a done stage
    assert r.status_code == 200 and en_curso(web_ctx, uid) == "bc_san_quintin"
    estado = r.json()["orden"]["viajes"][0]
    assert next(e for e in estado["etapas"] if e["id"] == "bc_guerrero_negro")["estado"] == "a_medias"
    assert next(e for e in estado["etapas"] if e["id"] == "bc_guerrero_negro")["km_hechos"] == pytest.approx(20, abs=0.01)
    assert next(e for e in estado["etapas"] if e["id"] == "bc_san_quintin")["accion"] == "repeat"
    terminar(web_ctx, uid, date(2026, 12, 2))
    assert en_curso(web_ctx, uid) == "bc_guerrero_negro"
    with web_ctx.sesiones() as db:
        assert sellos(db, uid)["bc_san_quintin"].idas == 2   # a repeat adds to the ×N and opens nothing
        assert viaje_estado._km_del_tramo(db, db.get(Usuario, uid), db.scalar(sa.select(ViajeTramo).where(ViajeTramo.cerrado.is_(False)))) \
            == pytest.approx(0.0, abs=0.06)
        previos = sum(t.km_fijo for t in db.scalars(sa.select(ViajeTramo).where(ViajeTramo.ruta == "bc_guerrero_negro", ViajeTramo.cerrado.is_(True))))
    assert previos == pytest.approx(20, abs=0.01)   # the km of the stage left aside are kept: it resumes with them
    estado = cl.get("/api/viaje").json()["orden"]["viajes"][0]
    assert next(e for e in estado["etapas"] if e["id"] == "bc_guerrero_negro")["km_hechos"] == pytest.approx(20, abs=0.1)


def test_example_all_done_repeats_3_and_goes_to_4_another_lap(web_ctx):
    uid, cl = persona(web_ctx)
    for s in ORDEN:
        sembrar_sello(web_ctx, uid, s)
    estado = cl.get("/api/viaje").json()["orden"]["viajes"][0]
    assert estado["completo"] is True and all(e["accion"] == "repeat" for e in estado["etapas"])
    empezar(web_ctx, uid, "bc_catavina")
    terminar(web_ctx, uid, date(2026, 12, 1))
    assert en_curso(web_ctx, uid) == "bc_guerrero_negro"
    terminar(web_ctx, uid, date(2026, 12, 2))
    with web_ctx.sesiones() as db:
        s = sellos(db, uid)
        assert s["bc_catavina"].idas == 2 and s["bc_guerrero_negro"].idas == 2 and s["bc_ensenada"].idas == 1


def test_a_closed_stage_is_refused_naming_the_one_to_finish(web_ctx):
    uid, cl = persona(web_ctx)
    sembrar_sello(web_ctx, uid, "bc_ensenada")
    r = elegir(cl, "bc_catavina")
    assert r.status_code == 400 and r.json()["error"] == "etapa_cerrada"
    assert r.json()["terminar"] == {"id": "bc_san_quintin", "nombre": "San Quintín"} and r.json()["mensaje"] == "Termina primero San Quintín."
    with web_ctx.sesiones() as db:
        assert viaje_de(db, uid) is None   # nothing moved


def test_the_stage_under_way_chosen_again_changes_nothing(web_ctx):
    uid, cl = persona(web_ctx)
    elegir(cl, "bc_ensenada")
    with web_ctx.sesiones() as db:
        correr(db, uid, "2026-11-26", 10)
    elegir(cl, "bc_ensenada")
    with web_ctx.sesiones() as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(ViajeTramo)) == 1


def test_walking_a_stage_counts_as_done_and_opens_the_next_in_the_same_version(web_ctx):
    uid, cl = persona(web_ctx)
    empezar(web_ctx, uid, "bc_ensenada", "caminar")
    with web_ctx.sesiones() as db:
        correr(db, uid, "2026-11-26", 18.5, "walking")   # walking and running both add km
    revisar(web_ctx, uid, date(2026, 11, 27))
    with web_ctx.sesiones() as db:
        assert set(sellos(db, uid)) == {"bc_ensenada__caminata"} and viaje_de(db, uid).ruta == "bc_san_quintin__caminata"
    estado = cl.get("/api/viaje").json()["orden"]["viajes"][0]
    assert estado["etapas"][0]["hecha"] is True and estado["etapas"][0]["accion"] == "repeat" and estado["version"] == "caminar"
    # repeating it running gives the other stamp and the stage keeps counting once
    elegir(cl, "bc_ensenada", "correr")
    terminar(web_ctx, uid, date(2026, 12, 1))
    with web_ctx.sesiones() as db:
        assert set(sellos(db, uid)) == {"bc_ensenada__caminata", "bc_ensenada"}
    assert cl.get("/api/viaje").json()["orden"]["viajes"][0]["etapas"][0]["veces"] == 2


def test_a_stage_keeps_the_length_it_started_with_when_the_version_changes_half_way(web_ctx):
    uid, cl = persona(web_ctx)
    empezar(web_ctx, uid, "bc_ensenada", "caminar")
    with web_ctx.sesiones() as db:
        correr(db, uid, "2026-11-26", 10)
    elegir(cl, "bc_ensenada", "correr")   # another version is another stage under way: the walking one is left aside with its 10 km
    estado = cl.get("/api/viaje").json()["orden"]["viajes"][0]
    assert estado["etapas"][0]["km"] == round(sola("bc_ensenada"), 1)
    elegir(cl, "bc_ensenada", "caminar")
    estado = cl.get("/api/viaje").json()["orden"]["viajes"][0]
    assert estado["etapas"][0]["km"] == round(sola("bc_ensenada", True), 1) and estado["etapas"][0]["km_hechos"] == pytest.approx(10, abs=0.1)


# ---- Between trips and the switch ----
def test_changing_to_another_trip_and_back_keeps_the_place_where_each_was(web_ctx):
    uid, cl = persona(web_ctx)
    cl.post("/api/viaje/elegir", data={"csrf": csrf_de(cl.get("/ajustes").text), "pais": "yucatan", "ruta": "progreso"})
    with web_ctx.sesiones() as db:
        correr(db, uid, "2026-11-25", 12)
    r = elegir(cl, "bc_ensenada")   # leaves Yucatán half way
    assert r.status_code == 200 and en_curso(web_ctx, uid) == "bc_ensenada"
    with web_ctx.sesiones() as db:
        correr(db, uid, "2026-11-25", 7)
    cl.post("/api/viaje/elegir", data={"csrf": csrf_de(cl.get("/ajustes").text), "pais": "yucatan", "ruta": "progreso"})
    body = cl.get("/api/viaje").json()
    assert body["estado"] == "en_camino" and body["pais"]["id"] == "yucatan" and body["km"] == pytest.approx(12.0, abs=0.1)   # the 7 km went to Baja
    elegir(cl)   # back to Baja: resumes the stage left aside
    estado = cl.get("/api/viaje").json()["orden"]["viajes"][0]
    assert estado["ruta_actual"] == "bc_ensenada" and estado["etapas"][0]["km_hechos"] == pytest.approx(7, abs=0.1)


def test_switch_off_in_the_middle_of_a_stage_and_on_again(web_ctx):
    uid, cl = persona(web_ctx)
    elegir(cl, "bc_ensenada")
    with web_ctx.sesiones() as db:
        correr(db, uid, "2026-11-26", 40)
    revisar(web_ctx, uid, date(2026, 11, 27))   # stamped, stage 2 under way with 3.3 km
    with web_ctx.sesiones() as db:
        correr(db, uid, "2026-11-28", 5)
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", uid, False)
    body = cl.get("/api/viaje").json()
    assert "orden" not in body and body["estado"] == "sin_ruta" and body["pais"]["id"] == "yucatan"
    assert "baja_california" not in str(body) and "bc_" not in str(body) and "Ensenada" not in str(body)
    with web_ctx.sesiones() as db:
        viaje = viaje_de(db, uid)
        assert viaje.pais == "yucatan" and viaje.ruta is None and "bc_ensenada" in sellos(db, uid)   # nothing lost
    # something is done with the app of today, then back on
    cl.post("/api/viaje/elegir", data={"csrf": csrf_de(cl.get("/ajustes").text), "pais": "yucatan", "ruta": "progreso"})
    cl.post("/api/viaje/abandonar", data={"csrf": csrf_de(cl.get("/ajustes").text), "ruta": "progreso"})
    prender(web_ctx, uid)
    estado = cl.get("/api/viaje").json()["orden"]["viajes"][0]
    assert estado["etapas"][0]["hecha"] and estado["activo"] is False and estado["siguiente_sello"]["id"] == "bc_san_quintin"
    assert estado["etapas"][1]["km_hechos"] == pytest.approx(40 - sola("bc_ensenada") + 5, abs=0.2)   # the stage left aside kept its km
    elegir(cl)
    assert cl.get("/api/viaje").json()["orden"]["viajes"][0]["ruta_actual"] == "bc_san_quintin"


def test_switch_off_hides_baja_from_every_list_but_the_stamps_stay(web_ctx):
    uid, cl = persona(web_ctx)
    elegir(cl, "bc_ensenada")
    with web_ctx.sesiones() as db:
        correr(db, uid, "2026-11-25", 40)
    revisar(web_ctx, uid)
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", uid, False)
    texto = cl.get("/api/viaje").text + cl.get("/data.json").text + cl.get("/api/app/monito").text
    assert "bc_" not in texto and "Ensenada" not in texto and "baja_california" not in texto
    with web_ctx.sesiones() as db:
        assert viaje_llegada.de(db, uid, "p", D0) is None


# ---- Account ----
def test_account_export_and_deletion_with_an_ordered_trip(web_ctx):
    import io
    import json
    import zipfile
    uid, cl = persona(web_ctx)
    empezar(web_ctx, uid)
    with web_ctx.sesiones() as db:
        correr(db, uid, "2026-11-25", 40)
    revisar(web_ctx, uid)
    z = zipfile.ZipFile(io.BytesIO(cl.get("/privacidad/mis-datos/descargar").content))
    exportado = json.loads(z.read("viaje.json"))
    assert exportado["viaje"]["pais"] == ZONA and {x["ruta"] for x in exportado["sellos"]} == {"bc_ensenada"}
    assert {t["ruta"] for t in exportado["tramos"]} == {"bc_ensenada", "bc_san_quintin"} and {x["lugar"] for x in exportado["lugares"]} >= {"ensenada"}
    with web_ctx.sesiones() as db:
        cuenta.borrar_cuenta(db, db.get(Usuario, uid))
        for tabla in (ViajeTramo, Sello, Viaje, PasoLugar):
            assert db.scalar(sa.select(sa.func.count()).select_from(tabla)) == 0


def test_merging_never_moves_the_ordered_trip_it_stays_on_the_absorbed_account(web_ctx):
    q, cl_q = persona(web_ctx, "q2@x.com")
    a, _ = persona(web_ctx, "a2@x.com")
    empezar(web_ctx, a)
    with web_ctx.sesiones() as db:
        correr(db, a, "2026-11-25", 40)
    revisar(web_ctx, a)
    with web_ctx.sesiones() as db:
        fusion.fusionar(db, db.get(Usuario, q), db.get(Usuario, a), "correo")
    with web_ctx.sesiones() as db:
        assert "bc_ensenada" in sellos(db, a) and sellos(db, q) == {} and viaje_de(db, q) is None   # nothing is deleted, nothing moves
    estado = cl_q.get("/api/viaje").json()["orden"]["viajes"][0]
    assert estado["activo"] is False and estado["etapas"][0]["hecha"] is False


# ---- Safety ----
def test_two_requests_at_once_count_the_arrival_once(web_ctx, monkeypatch):
    """The request that loses the race (the tramo was closed by the other one after it read it) stamps nothing and opens nothing."""
    uid, _ = persona(web_ctx)
    empezar(web_ctx, uid)
    with web_ctx.sesiones() as db:
        correr(db, uid, "2026-11-25", 40)
    original = viaje_estado._acts
    llamadas = []

    def carrera(db, usuario_id, t):
        acts = original(db, usuario_id, t)
        if not llamadas:   # the other request closes the stage right after this one has read the km
            llamadas.append(1)
            with web_ctx.sesiones() as otra:
                otra.execute(sa.update(ViajeTramo).where(ViajeTramo.id == t.id).values(cerrado=True, km_fijo=sola("bc_ensenada")))
                otra.commit()
        return acts

    monkeypatch.setattr(viaje_estado, "_acts", carrera)
    assert revisar(web_ctx, uid) is None
    monkeypatch.setattr(viaje_estado, "_acts", original)
    with web_ctx.sesiones() as db:
        assert sellos(db, uid) == {} and db.scalar(sa.select(sa.func.count()).select_from(ViajeTramo)) == 1   # the winner would do both


def test_abandon_and_preview_do_not_touch_an_ordered_trip(web_ctx):
    uid, cl = persona(web_ctx)
    elegir(cl, "bc_ensenada")
    antes = cl.get("/api/viaje").json()["orden"]
    r = cl.post("/api/viaje/abandonar", data={"csrf": csrf_de(cl.get("/ajustes").text), "ruta": "bc_ensenada"})
    assert r.status_code == 200 and r.json()["orden"] == antes and en_curso(web_ctx, uid) == "bc_ensenada"
    assert cl.get(f"/api/viaje?pais={ZONA}").json()["orden"] == antes


def test_the_double_tap_that_starts_the_trip_twice_is_one_trip(web_ctx):
    uid, cl = persona(web_ctx)
    assert elegir(cl, "bc_ensenada").status_code == 200 and elegir(cl, "bc_ensenada").status_code == 200
    with web_ctx.sesiones() as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(Viaje)) == 1 and db.scalar(sa.select(sa.func.count()).select_from(ViajeTramo)) == 1
