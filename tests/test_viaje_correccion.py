"""Simulation round 3: a trip whose arrival came from an activity that was later corrected must not swallow the next trip's km."""
from datetime import date, datetime

import sqlalchemy as sa

from web import viaje_estado
from web.modelos import ActividadManual, Usuario, ViajeTramo
from ayudas import listo

AHORA = datetime(2027, 1, 1, 12, 0)


def caminata(db, uid, dia, km, creada=AHORA):
    a = ActividadManual(usuario_id=uid, fecha=dia, tipo="caminar", distancia_m=round(km * 1000), duracion_s=3600, creada=creada,
                        actualizada=creada)
    db.add(a)
    db.commit()
    return a.id


def km_del_viaje(db, usuario, hoy):
    viaje = viaje_estado.viaje_de(db, usuario)
    viaje_estado.revisar(db, usuario, hoy)
    return round(viaje_estado.km_actual(db, usuario, viaje), 1)


def test_corrected_phantom_arrival_does_not_eat_the_next_trip(web_ctx):
    uid, _ = listo(web_ctx)
    with web_ctx.sesiones() as db:
        usuario = db.get(Usuario, uid)
        viaje_estado.empezar(db, usuario, "yucatan", "chichen__caminata", date(2027, 1, 1))   # 30 km on foot
        mala = caminata(db, uid, date(2027, 1, 1), 52.0)   # typo: 5.2 km typed as 52
        assert viaje_estado.revisar(db, usuario, date(2027, 1, 1))["ruta"] == "chichen__caminata"
        db.get(ActividadManual, mala).distancia_m = 5200   # she corrects it
        db.commit()
        viaje_estado.elegir(db, usuario, "izamal__caminata", date(2027, 1, 2))   # 20 km on foot
        caminata(db, uid, date(2027, 1, 4), 4.0)
        caminata(db, uid, date(2027, 1, 5), 3.6)
        assert km_del_viaje(db, usuario, date(2027, 1, 5)) == 7.6


def test_abandon_and_come_back_keeps_what_was_walked(web_ctx):
    """Same state, but she abandons and picks the route again: it resumes at what the route had saved."""
    uid, _ = listo(web_ctx)
    with web_ctx.sesiones() as db:
        usuario = db.get(Usuario, uid)
        viaje_estado.empezar(db, usuario, "yucatan", "chichen__caminata", date(2027, 1, 1))
        mala = caminata(db, uid, date(2027, 1, 1), 52.0)
        viaje_estado.revisar(db, usuario, date(2027, 1, 1))
        db.get(ActividadManual, mala).distancia_m = 5200
        db.commit()
        viaje_estado.elegir(db, usuario, "izamal__caminata", date(2027, 1, 2))
        caminata(db, uid, date(2027, 1, 4), 4.0)
        viaje_estado.abandonar(db, usuario, "izamal__caminata", date(2027, 1, 5))
        viaje_estado.elegir(db, usuario, "izamal__caminata", date(2027, 1, 6))
        assert km_del_viaje(db, usuario, date(2027, 1, 6)) == 4.0


def test_account_already_stuck_recovers_what_the_abandoned_route_lost(web_ctx):
    """State written by the old code: the corrected arrival left a discount of 30 and the abandoned Izamal tramo saved 0 km."""
    from web.modelos import Viaje
    uid, _ = listo(web_ctx)
    with web_ctx.sesiones() as db:
        usuario = db.get(Usuario, uid)
        viaje = Viaje(usuario_id=uid, pais="yucatan", ruta=None, desde=date(2027, 1, 1), abandonado=True)
        db.add(viaje)
        db.flush()
        creado = datetime(2027, 1, 2, 13, 0)
        db.add_all([
            ViajeTramo(viaje_id=viaje.id, ruta="chichen__caminata", usuario_id=uid, desde=date(2027, 1, 1), descuento_km=0.0, km_fijo=30.0,
                       cerrado=True, creado=datetime(2027, 1, 1, 13, 0)),
            ViajeTramo(viaje_id=viaje.id, ruta="izamal__caminata", usuario_id=uid, desde=date(2027, 1, 1), descuento_km=30.0, km_fijo=0.0,
                       cerrado=True, creado=creado),
            ViajeTramo(viaje_id=viaje.id, ruta="progreso__caminata", usuario_id=uid, desde=date(2027, 1, 7), descuento_km=0.0, previo_km=0.0,
                       creado=datetime(2027, 1, 7, 13, 0))])
        db.commit()
        caminata(db, uid, date(2027, 1, 1), 5.2)    # the corrected walk
        caminata(db, uid, date(2027, 1, 4), 4.0)
        caminata(db, uid, date(2027, 1, 5), 3.6)
        viaje.ruta, viaje.abandonado = "progreso__caminata", False
        db.commit()
        viaje_estado.revisar(db, usuario, date(2027, 1, 7))
        saved = viaje_estado.km_por_ruta(db, usuario, viaje, [{"id": "izamal__caminata", "km": 20.0}])
        assert round(saved["izamal__caminata"], 1) == 7.6


def test_abandoned_walking_trip_lists_walking_routes_with_their_saved_km(web_ctx):
    """«Abandonar ruta» promises to remember: the picker must show the walking Progreso with its km, and both versions with their own km."""
    from test_web_viaje import corrida, token
    uid, cl = listo(web_ctx)
    assert cl.post("/api/viaje/elegir", data={"csrf": token(cl), "pais": "yucatan", "ruta": "progreso", "version": "caminar"}).status_code == 200
    corrida(web_ctx, uid, "a", "2026-12-01", 6)
    assert cl.post("/api/viaje/abandonar", data={"csrf": token(cl), "ruta": "progreso__caminata"}).status_code == 200
    d = cl.get("/api/viaje").json()
    assert d["estado"] == "sin_ruta"
    fila = next(r for r in d["rutas"] if r["id"].startswith("progreso"))
    assert fila["id"] == "progreso__caminata" and fila["avance_km"] == 6.0
    assert fila["versiones"]["caminar"]["resumen"] == "6 de 10 km"
    assert fila["versiones"]["correr"]["resumen"] == "0 de 35 km"


def test_a_place_crossed_before_is_never_new_again_on_another_route(web_ctx):
    """Simulation round 3: the garment of a place belongs to the person once; crossing the same place in another trip or route (a new
    `PasoLugar` row) must not mark it «nuevo» again. Only the first crossing counts, whatever the origin."""
    from web.modelos import PasoLugar
    uid, _ = listo(web_ctx)
    hoy = date(2027, 1, 7)
    with web_ctx.sesiones() as db:
        db.add_all([PasoLugar(usuario_id=uid, pais="yucatan", ruta="vuelta__caminata", clave="g1", lugar="campeche", fecha=date(2026, 12, 1)),
                    PasoLugar(usuario_id=uid, pais="yucatan", ruta="vuelta__caminata", clave="g2", lugar="campeche", fecha=date(2027, 1, 6)),
                    PasoLugar(usuario_id=uid, pais="yucatan", ruta="izamal", clave="p", lugar="izamal", fecha=date(2027, 1, 6))])
        db.commit()
        pasos = [({}, "yucatan", "campeche"), ({}, "yucatan", "izamal")]
        viaje_estado.marcar_nuevos(db, uid, hoy, pasos)
        assert [p.get("nuevo") for p, _, _ in pasos] == [None, True]


def test_prize_is_stored_when_the_activity_is_saved_and_dated_the_day_it_was_earned(web_ctx):
    """Simulation round 3: arriving through a saved walk gives dance 1 at once (nobody opens anything), dated the day of the arrival."""
    from datetime import timezone
    from test_web_viaje import token
    from web.modelos import Premio
    uid, cl = listo(web_ctx)   # the clock of `listo`: 2026-11-25
    with web_ctx.sesiones() as db:   # not the person's first revision (that one is a silent backfill)
        db.add(Premio(usuario_id=uid, zona="_", clave="inicio", fecha=date(2026, 11, 20), avisado=True))
        db.commit()
    assert cl.post("/api/viaje/elegir", data={"csrf": token(cl), "pais": "yucatan", "ruta": "progreso", "version": "caminar"}).status_code == 200
    web_ctx.app.state.reloj = lambda: datetime(2026, 11, 26, 18, 0, tzinfo=timezone.utc)
    r = cl.get("/caminata/nueva")
    from ayudas import csrf_de
    r = cl.post("/caminata/nueva", data={"csrf": csrf_de(r.text), "dia": "ayer", "km": "10", "h": "1", "min": "40"})   # 10 km: the walking Progreso
    assert r.status_code == 303
    with web_ctx.sesiones() as db:
        premios = {(p.zona, p.clave): p.fecha for p in db.scalars(sa.select(Premio).where(Premio.usuario_id == uid))}
    assert premios[("yucatan", "baile1")] == date(2026, 11, 25)
