"""Trips that started BEFORE the levels (docs/PLAN_NIVELES_RUTAS.md) keep measuring the route as it was: the km below are today's old values,
written here as fixtures so the test keeps passing after the yaml changes. These rows carry no `km_ruta` (that is what «from before» means)."""
from datetime import date

import pytest

from web import viaje_grupo
from web.modelos import DatoGarmin, Sello, Viaje, ViajeTramo
from ayudas import listo
from test_web_viaje_grupo import Mundo

D = date


def corrida(db, uid, clave, dia, km, tipo="running"):
    db.add(DatoGarmin(usuario_id=uid, tipo="actividad", clave=clave,
                      contenido={"id": clave, "startTimeLocal": f"{dia}T07:00:00", "activityType": {"typeKey": tipo}, "distance": km * 1000}))
    db.commit()


def viaje_viejo(web_ctx, ruta, pais="yucatan"):
    uid, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:
        viaje = Viaje(usuario_id=uid, pais=pais, ruta=ruta, desde=D(2026, 11, 20))
        db.add(viaje)
        db.flush()
        db.add(ViajeTramo(viaje_id=viaje.id, ruta=ruta, usuario_id=uid, desde=D(2026, 11, 20), descuento_km=0.0, abierto=D(2026, 11, 20)))
        db.commit()
    return uid, cl


@pytest.mark.parametrize("ruta,pais,total,primera_parada", [("cancun", "yucatan", 310, ("Chichén Itzá", 120)),
                                                             ("campeche", "yucatan", 250, ("Uxmal", 80)),
                                                             ("maastricht", "holanda", 225, ("Róterdam", 25)),
                                                             ("giethoorn", "holanda", 165, ("Utrecht", 62))])
def test_un_viaje_personal_de_antes_mide_lo_de_antes(web_ctx, ruta, pais, total, primera_parada):
    uid, cl = viaje_viejo(web_ctx, ruta, pais)
    with web_ctx.sesiones() as db:
        corrida(db, uid, "a", "2026-11-22", total - 10)
    d = cl.get("/api/viaje").json()
    assert d["estado"] == "en_camino"
    assert d["ruta"]["km"] == total and d["km"] == total - 10 and d["faltan"] == 10
    assert [(p["nombre"], p["km"]) for p in d["ruta"]["paradas"]][0] == primera_parada
    with web_ctx.sesiones() as db:
        corrida(db, uid, "b", "2026-11-23", 14)
    d = cl.get("/api/viaje").json()
    assert d["estado"] == "llego" and d["sobrante"] == 4
    with web_ctx.sesiones() as db:
        assert db.query(Sello).filter_by(usuario_id=uid, ruta=ruta, clave="p").count() == 1


def test_un_viaje_personal_de_antes_en_caminata_mide_un_cuarto_de_lo_de_antes(web_ctx):
    uid, cl = viaje_viejo(web_ctx, "chichen__caminata")   # the old chichen was 120 km: its walking version 30
    with web_ctx.sesiones() as db:
        corrida(db, uid, "a", "2026-11-22", 25, "walking")
    d = cl.get("/api/viaje").json()
    assert d["estado"] == "en_camino" and d["ruta"]["km"] == 30 and d["faltan"] == 5
    with web_ctx.sesiones() as db:
        corrida(db, uid, "b", "2026-11-23", 6, "walking")
    assert cl.get("/api/viaje").json()["estado"] == "llego"


def grupo_viejo(m, ruta, pais="yucatan"):
    with m.ctx.sesiones() as db:
        viaje = Viaje(grupo_id=m.gid, pais=pais, ruta=ruta, desde=D(2026, 11, 20), sentido="ida")
        db.add(viaje)
        db.flush()
        db.add_all(ViajeTramo(viaje_id=viaje.id, ruta=ruta, usuario_id=u, desde=D(2026, 11, 20), descuento_km=0.0, sentido="ida",
                              abierto=D(2026, 11, 20)) for u in m.ids.values())
        db.commit()


@pytest.mark.parametrize("ruta,pais,total", [("cancun", "yucatan", 310), ("bacalar", "yucatan", 390), ("vuelta", "yucatan", 600),
                                             ("groninga", "holanda", 240), ("santiago", "camino_primitivo", 313)])
def test_un_viaje_de_grupo_de_antes_mide_lo_mismo_con_cualquier_numero_de_personas(web_ctx, ruta, pais, total):
    m = Mundo(web_ctx)
    grupo_viejo(m, ruta, pais)
    m.corre("Ana", 22, 100)
    m.corre("Beto", 22, 100)
    d = m.ver().json()
    assert d["estado"] == "en_camino" and d["ruta"]["km"] == total and d["km"] == 200 and d["faltan"] == total - 200
    with m.ctx.sesiones() as db:   # someone joins in the middle: the trip does not change
        m.nuevo(db, "Dora")
        viaje_grupo.entra(db, m.gid, m.ids["Dora"], D(2026, 11, 22))
        db.commit()
    d = m.ver().json()
    assert d["ruta"]["km"] == total and d["km"] == 200
    m.corre("Dora", 23, total - 200 + 3)   # everybody's km add, also the newcomer's
    d = m.ver().json()
    assert d["estado"] == "llego"
    with m.ctx.sesiones() as db:
        assert db.query(Sello).filter_by(ruta=ruta, clave=f"g{m.gid}").count() >= 3
