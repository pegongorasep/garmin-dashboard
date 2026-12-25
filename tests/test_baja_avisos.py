"""B4: Baja California in «Mientras no estabas», in the monthly count and in the arrival card, only for who has the switch on."""
from datetime import date, datetime, timedelta, timezone

import pytest

from ayudas import listo
from web import viajes_en_orden
from web.modelos import DatoGarmin, Premio, Sello, UsoDiario

HOY = date(2026, 11, 25)
ZONA = "baja_california"


def dia(n: int) -> date:
    return HOY - timedelta(days=n)


def preparar(ctx, uid, encendido):
    with ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", uid, encendido)
        db.add(UsoDiario(usuario_id=uid, dia=dia(9), evento="abrir", veces=1))
        db.add(Sello(usuario_id=uid, pais=ZONA, ruta="bc_ensenada", clave="p", fecha=dia(5), ultima=dia(5), idas=1))
        db.add(Premio(usuario_id=uid, zona=ZONA, clave="baile1", fecha=dia(5)))
        db.add(Premio(usuario_id=uid, zona=ZONA, clave="paliacate", fecha=dia(5)))
        db.commit()


def test_while_you_were_away_names_the_town_and_the_prizes_with_the_switch_on(web_ctx):
    uid, cl = listo(web_ctx)
    preparar(web_ctx, uid, True)
    filas = cl.get("/data.json").json()["ui"]["mientras"]["filas"]
    assert any(f.startswith("Llegaste a Ensenada · ") for f in filas)
    assert any(f.startswith("Ganaste: Nuevo baile: Calabaceado 1 · ") for f in filas)
    assert any(f.startswith("Ganaste: Nueva prenda: Paliacate vaquero · ") for f in filas)


def test_while_you_were_away_says_nothing_of_baja_with_the_switch_off(web_ctx):
    uid, cl = listo(web_ctx)
    preparar(web_ctx, uid, False)
    assert "mientras" not in cl.get("/data.json").json()["ui"]


@pytest.mark.parametrize("encendido,esperado", [(True, 1), (False, 0)])
def test_monthly_count(web_ctx, encendido, esperado):
    uid, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", uid, encendido)
        db.add(Sello(usuario_id=uid, pais=ZONA, ruta="bc_ensenada", clave="p", fecha=date(2026, 10, 20), ultima=date(2026, 10, 20), idas=1))
        db.add(DatoGarmin(usuario_id=uid, tipo="actividad", clave="o1", contenido={"id": "o1", "startTimeLocal": "2026-10-20T07:00:00",
                          "activityType": {"typeKey": "running"}, "distance": 5000, "duration": 1800}))
        db.commit()
    web_ctx.app.state.reloj = lambda: datetime(2026, 11, 3, 18, 0, tzinfo=timezone.utc)
    assert cl.get("/data.json").json()["hoy"]["tu_mes"]["llegadas"] == esperado


# ---- the passport page of Baja, its goal medals and the sticker album ----
from web.modelos import PasoLugar   # noqa: E402


def pasaporte(cl):
    return cl.get("/api/viaje").json()["pasaporte"]


def baja_con(web_ctx, uid, etapas, lugares, encendido=True):
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", uid, encendido)
        for k, sid in enumerate(etapas):
            db.add(Sello(usuario_id=uid, pais=ZONA, ruta=sid, clave="p", fecha=dia(20 - k), ultima=dia(20 - k), idas=1))
        for k, lid in enumerate(lugares):
            db.add(PasoLugar(usuario_id=uid, pais=ZONA, ruta="bc_ensenada", clave="p", lugar=lid, fecha=dia(20 - k)))
        db.commit()


def test_passport_page_of_baja_with_goal_medal_and_album(web_ctx):
    uid, cl = listo(web_ctx)
    baja_con(web_ctx, uid, ["bc_ensenada", "bc_san_quintin", "bc_catavina"], ["rosarito", "ensenada", "san_vicente", "colonet", "san_quintin", "el_rosario", "catavina"])
    pas = pasaporte(cl)
    hoja = next(h for h in pas["hojas"] if h["pais"] == ZONA)
    assert hoja["nombre"] == "Baja California" and hoja["cuenta"] == "3 de 9 destinos"
    assert [s["ruta"] for s in hoja["sellos"] if s["hecho"]] == ["bc_ensenada", "bc_san_quintin", "bc_catavina"]
    assert len([s for s in hoja["sellos"] if not s["hecho"]]) == 6
    por = {s["ruta"]: s for s in hoja["sellos"]}
    assert por["bc_catavina"]["meta"] is True and por["bc_catavina"]["medalla"] == {"nombre": "Medalla de Cataviña", "dibujo": "cirio"}
    assert "medalla" not in por["bc_ensenada"] and por["bc_ensenada"].get("meta") is False
    assert por["bc_catavina"]["escenas"]["llegada"] == "llegada-catavina" and por["bc_san_quintin"]["escenas"]["salida"] == "salida-ensenada"
    assert hoja["oro"]["hecho"] is False
    album = hoja["credencial"]
    assert album["titulo"] == "Álbum de estampitas" and album["cuenta"] == "7 de 21"
    assert len(album["casillas"]) == 21 and album["casillas"][0]["nombre"] == "Tijuana"
    assert [c["nombre"] for c in album["casillas"] if c["fecha"]] == ["Rosarito", "Ensenada", "San Vicente", "Colonet", "San Quintín", "El Rosario", "Cataviña"]
    assert any(f"{ZONA}/bc_ensenada/p" == x for x in pas["orden"])


def test_the_sticker_of_the_start_has_the_day_the_trip_really_began_also_from_another_trip(web_ctx):
    """An older trip never dates it, and going to another trip does not take it away."""
    from web.modelos import Viaje, ViajeTramo
    uid, cl = listo(web_ctx)
    baja_con(web_ctx, uid, ["bc_ensenada"], ["ensenada"])
    with web_ctx.sesiones() as db:
        v = Viaje(usuario_id=uid, pais="yucatan", ruta=None, desde=dia(90), abandonado=True)
        db.add(v)
        db.flush()
        db.add(ViajeTramo(viaje_id=v.id, ruta="progreso", usuario_id=uid, desde=dia(90), abierto=dia(90), km_fijo=5.0, cerrado=True))
        db.add(ViajeTramo(viaje_id=v.id, ruta="bc_ensenada", usuario_id=uid, desde=dia(90), abierto=dia(25), km_fijo=36.0, cerrado=True))
        db.commit()
    for zona in ("yucatan", ZONA):
        with web_ctx.sesiones() as db:
            db.query(Viaje).filter_by(usuario_id=uid).one().pais = zona
            db.commit()
        salida = next(h for h in pasaporte(cl)["hojas"] if h["pais"] == ZONA)["credencial"]["casillas"][0]
        assert salida["nombre"] == "Tijuana" and salida["fecha"] == "31 oct", (zona, salida)


def test_the_credential_of_the_camino_dates_oviedo_by_its_own_routes(web_ctx):
    """The same mistake in today's Camino: a person who came from Yucatán got the day of that trip in Oviedo."""
    from web.modelos import Viaje, ViajeTramo
    uid, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:
        v = Viaje(usuario_id=uid, pais="camino_primitivo", ruta=None, desde=dia(90), abandonado=True)
        db.add(v)
        db.flush()
        db.add(ViajeTramo(viaje_id=v.id, ruta="progreso", usuario_id=uid, desde=dia(90), abierto=dia(90), km_fijo=30.0, cerrado=True))
        db.add(ViajeTramo(viaje_id=v.id, ruta="salas", usuario_id=uid, desde=dia(90), abierto=dia(25), km_fijo=20.0, cerrado=True))
        db.commit()
    oviedo = next(h for h in pasaporte(cl)["hojas"] if h["pais"] == "camino_primitivo")["credencial"]["casillas"][0]
    assert oviedo["nombre"] == "Oviedo" and oviedo["fecha"] == "31 oct"


def test_passport_has_no_baja_with_the_switch_off(web_ctx):
    uid, cl = listo(web_ctx)
    baja_con(web_ctx, uid, ["bc_ensenada"], ["ensenada"], encendido=False)
    pas = pasaporte(cl)
    assert all(h["pais"] != ZONA for h in pas["hojas"]) and not any(x.startswith(ZONA) for x in pas["orden"])


def test_arrival_card_of_a_goal_has_the_medal_and_the_scene(web_ctx):
    uid, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", uid, True)
        db.add(Sello(usuario_id=uid, pais=ZONA, ruta="bc_catavina", clave="p", fecha=HOY, ultima=HOY, idas=1))
        db.commit()
    from web import viaje_llegada
    with web_ctx.sesiones() as db:
        ll = viaje_llegada.de(db, uid, "p", HOY, "es")
    assert ll["ruta_id"] == "bc_catavina" and ll["sello"]["meta"] is True and ll["sello"]["medalla"]["nombre"] == "Medalla de Cataviña"
    assert ll["escena"] == "llegada-catavina"


def test_validator_accepts_the_baja_prize_globito():
    from dashboard import validar
    for clave in ("baile1", "botas", "oro", "mascota"):
        paso = {"cosa": f"premio_baja_california_{clave}", "titulo": "t", "dato": "d", "zona": "baja_california"}
        assert validar._premio_vale(paso), clave
    assert not validar._premio_vale({"cosa": "premio_baja_california_x", "titulo": "t", "dato": "d", "zona": "baja_california"})


def test_a_stamp_won_alone_says_the_km_of_who_goes_alone(web_ctx):
    """The catalogue has the team length: alone it is a third, and half of that walking."""
    from dashboard import etapas
    from viaje import orden
    uid, cl = listo(web_ctx)
    baja_con(web_ctx, uid, ["bc_ensenada", "bc_san_quintin__caminata"], ["ensenada"])
    equipo = {s["id"]: s["km"] for s in orden.load(ZONA)["stages"]}
    km = {s["ruta"]: s["km"] for s in next(h for h in pasaporte(cl)["hojas"] if h["pais"] == ZONA)["sellos"]}
    assert km["bc_ensenada"] == round(etapas.stage_km(equipo["bc_ensenada"], alone=True))
    assert km["bc_san_quintin__caminata"] == round(etapas.stage_km(equipo["bc_san_quintin"], alone=True, walking=True))
    assert km["bc_catavina"] == round(etapas.stage_km(equipo["bc_catavina"], alone=True))   # and the holes too
