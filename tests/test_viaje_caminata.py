"""R4 (docs/PLAN_RUTAS_CAMINATA.md): the walking version `<id>__caminata` is derived by the loader and works in the engine unchanged."""
from datetime import date

import pytest
import sqlalchemy as sa

import viaje as datos_viaje
from dashboard import viaje as v
from web import premios, viaje_llegada
from web.modelos import PasoLugar, Sello, ViajeTramo
from ayudas import listo
from test_viaje_sello_de_paso import CAMINO, sellos
from test_web_premios import usuario
from test_web_viaje import corrida, elegir
from test_web_viaje_grupo_hoy import con_grupo, corre
from test_web_viaje_hoy import empezar, viaje

SUF = datos_viaje.SUFIJO_CAMINATA


def todas(zona):
    d = datos_viaje.cargar(zona)
    return list(zip(d["rutas"] + d["grupo"], d["rutas_caminata"] + d["grupo_caminata"]))


@pytest.mark.parametrize("zona", datos_viaje.PAISES)
def test_derived_routes_of_every_zone(zona):
    pares = todas(zona)
    assert pares
    for base, c in pares:
        assert c["id"] == base["id"] + SUF and c["nombre"] == base["nombre"] and c["caminata"] is True and "caminata" not in base
        assert [p["id"] for p in c["paradas"]] == [p["id"] for p in base["paradas"]]   # same places
        if base["nivel"] is not None:   # the ladder: the walking km come from the table in the yaml, not from a calculation
            assert c["km"] == base["km_tabla"] >= len(c["paradas"])
        else:   # no table: a quarter, rounded
            assert c["km"] == datos_viaje.km_caminata(base["km"]) and c["km"] % 5 == 0 and (c["km"] % 10 == 0 or c["km"] < 100)
        kms = [p["km"] for p in c["paradas"]]
        assert kms[-1] == c["km"] and all(k == int(k) and k >= 1 for k in kms)
        assert all(b > a for a, b in zip(kms, kms[1:])), c["id"]   # strictly increasing: never two stops on the same km


def test_examples_and_rounding_rules():
    assert [datos_viaje.km_caminata(k) for k in (40, 47, 94, 389, 400, 600, 1300)] == [10, 10, 25, 95, 100, 150, 330]
    santiago = datos_viaje.ruta_de(CAMINO, "santiago" + SUF)
    assert santiago["km"] == 80 and [p["km"] for p in santiago["paradas"]][:3] == [6, 12, 17] and santiago["paradas"][-1]["id"] == "santiago"
    progreso = datos_viaje.ruta_de("yucatan", "progreso" + SUF)
    assert progreso["km"] == 8 and [p["km"] for p in progreso["paradas"]] == [4, 8]   # from the table
    # a crowded route is nudged minimally and keeps its last stop at the total
    crowded = datos_viaje.derivar_caminata({"id": "x", "km": 40, "paradas": [{"id": f"p{i}", "km": k} for i, k in enumerate((1, 2, 3, 4, 40))]})
    assert [p["km"] for p in crowded["paradas"]] == [1, 2, 3, 4, 10]


def test_helpers_and_lookups():
    assert datos_viaje.es_caminata("progreso" + SUF) and not datos_viaje.es_caminata("progreso") and not datos_viaje.es_caminata(None)
    assert datos_viaje.ruta_base("progreso" + SUF) == "progreso" == datos_viaje.ruta_base("progreso")
    assert datos_viaje.buscar_ruta("vuelta" + SUF, grupo=True)[0] == "yucatan"
    assert datos_viaje.buscar_ruta("nada" + SUF)[1] is None
    assert datos_viaje.ruta_de("yucatan", "nada" + SUF) is None
    # the screens' lists are not polluted
    for z in datos_viaje.PAISES:
        d = datos_viaje.cargar(z)
        assert not any(datos_viaje.es_caminata(r["id"]) for r in d["rutas"] + d["grupo"])
    # English texts follow too
    assert datos_viaje.ruta_de("yucatan", "progreso" + SUF, idioma="en")["nombre"] == datos_viaje.ruta_de("yucatan", "progreso", idioma="en")["nombre"]


def test_de_paso_stays_in_the_same_version():
    c = datos_viaje.cargar(CAMINO)
    fis_c = datos_viaje.ruta_de(CAMINO, "fisterra" + SUF)
    lista = datos_viaje.rutas_de_version(c, True)
    assert all(datos_viaje.es_caminata(r["id"]) for r in lista)
    assert v.rutas_que_completa(lista, fis_c, "lugo") == ["lugo" + SUF]
    # a walking route never completes running routes, even if given the mixed list
    mezcla = c["rutas"] + lista
    assert v.rutas_que_completa(mezcla, fis_c, "lugo") == ["lugo" + SUF]
    assert v.rutas_que_completa(mezcla, datos_viaje.ruta_de(CAMINO, "fisterra"), "lugo") == ["lugo"]


def test_return_leg_on_walking_route():
    d = datos_viaje.cargar("yucatan")
    c = datos_viaje.ruta_de("yucatan", "chichen" + SUF)
    assert v.tiene_regreso(d["inicio"]["id"], c)
    salida, atras = v.al_reves(d["inicio"], c)
    assert atras["km"] == c["km"] and atras["paradas"][-1]["id"] == d["inicio"]["id"] and atras["paradas"][-1]["km"] == c["km"]
    assert not v.tiene_regreso(d["inicio"]["id"], datos_viaje.ruta_de("yucatan", "vuelta" + SUF, grupo=True))


def test_points_count_walking_as_the_base_route(web_ctx):
    with web_ctx.sesiones() as db:
        a = usuario(db)
        db.add(Sello(usuario_id=a, pais="yucatan", ruta="progreso" + SUF, clave="p", fecha=date(2026, 11, 20), idas=1))
        db.commit()
        assert premios.puntos_de(db, a, "yucatan") == 1
        db.add(Sello(usuario_id=a, pais="yucatan", ruta="progreso", clave="p", fecha=date(2026, 11, 21), idas=1))   # same route, run: still 1
        db.commit()
        assert premios.puntos_de(db, a, "yucatan") == 1
        db.add(Sello(usuario_id=a, pais="yucatan", ruta="izamal" + SUF, clave="g3", fecha=date(2026, 11, 22), idas=1))
        db.commit()
        assert premios.puntos_de(db, a, "yucatan") == 2


def test_gold_stamp_reached_by_walking_arrivals(web_ctx):
    from dashboard import premios as motor
    with web_ctx.sesiones() as db:
        a = usuario(db)
        for z in ("camino_primitivo",):
            for r in datos_viaje.cargar(z)["rutas"]:
                db.add(Sello(usuario_id=a, pais=z, ruta=r["id"] + SUF, clave="p", fecha=date(2026, 11, 20), idas=1))
        db.commit()
        assert motor.sello_oro(CAMINO, premios.alcanzados(db, a, CAMINO))
        assert premios.puntos_de(db, a, CAMINO) == 4 and "oro" in premios.calificados(db, a)[CAMINO]


def test_personal_walking_trip_end_to_end(web_ctx):
    uid, cl = listo(web_ctx)
    empezar(cl, "progreso" + SUF)
    from test_web_viaje_hoy import garmin
    garmin(web_ctx, uid, "a", "2026-11-27", 10)
    d = viaje(cl)
    assert d["estado"] == "llego"
    ll = d["llegada"]
    assert (ll["ruta"], ll["ruta_id"], ll["id"]) == ("Progreso", "progreso" + SUF, "p-progreso" + SUF + "-ida-1")
    assert ll["sello"]["hecho"]
    assert {k[0]: k[1] for k in sellos(web_ctx)} == {"progreso" + SUF: "p"}
    with web_ctx.sesiones() as db:
        assert premios.puntos_de(db, uid, "yucatan") == 1
    # return leg opens on the walking route and works
    r = cl.post("/api/viaje/elegir", data={"csrf": __import__("test_web_viaje").token(cl), "pais": "yucatan", "ruta": "progreso" + SUF, "sentido": "regreso"})
    assert r.status_code == 200 and r.json()["estado"] == "en_camino"
    with web_ctx.sesiones() as db:
        ultimo = db.scalars(sa.select(ViajeTramo).order_by(ViajeTramo.id.desc())).first()
        assert (ultimo.ruta, ultimo.sentido) == ("progreso" + SUF, "regreso")
    # walking and then running the same route: still one point (the version changes only after abandoning the walking trip)
    assert cl.post("/api/viaje/elegir", data={"csrf": __import__("test_web_viaje").token(cl), "pais": "yucatan", "ruta": "progreso"}).status_code == 400
    cl.post("/api/viaje/abandonar", data={"csrf": __import__("test_web_viaje").token(cl), "ruta": "progreso" + SUF})
    elegir(cl, "progreso")
    garmin(web_ctx, uid, "b", "2026-11-27", 36)
    cl.get("/api/viaje")
    with web_ctx.sesiones() as db:
        assert db.scalar(sa.select(sa.func.count(Sello.id))) == 2
        assert premios.puntos_de(db, uid, "yucatan") == 1


def test_walking_trip_stamps_places_and_de_paso(web_ctx):
    uid, cl = listo(web_ctx)
    elegir(cl, "fisterra" + SUF, pais=CAMINO)
    corrida(web_ctx, uid, "a", "2026-11-25", 30)   # 30 km walking: Salas (5), Pola (25) and the first stops
    cl.get("/api/viaje")
    s = sellos(web_ctx)
    assert ("salas" + SUF, "p") in s and ("pola_allande" + SUF, "p") in s and all(k[0].endswith(SUF) for k in s)   # walking stamps only
    assert s[("pola_allande" + SUF, "p")][3] is True   # «de paso»
    with web_ctx.sesiones() as db:
        lugares = {x for x, in db.execute(sa.select(PasoLugar.lugar))}
        assert {"salas", "pola_allande"} <= lugares   # same place ids as the running version
        assert {t.ruta for t in db.scalars(sa.select(ViajeTramo))} == {"fisterra" + SUF}
        assert premios.puntos_de(db, uid, CAMINO) == 2


def test_group_walking_trip_arrival(web_ctx):
    uid, cl = listo(web_ctx)
    gid = con_grupo(web_ctx, uid, ruta="progreso" + SUF)
    corre(web_ctx, uid, 10, "2026-11-24")
    d = cl.get("/data.json").json()
    ll = d["ui"]["viajes_grupo"][0]["llegada"]
    assert ll["id"] == f"g{gid}-progreso{SUF}-ida-1" and ll["ruta"] == "Progreso" and ll["sello"]["grupo"] is True
    with web_ctx.sesiones() as db:
        assert viaje_llegada.de(db, uid, f"g{gid}", date(2026, 11, 25))["ruta_id"] == "progreso" + SUF
        assert premios.puntos_de(db, uid, "yucatan") == 1
