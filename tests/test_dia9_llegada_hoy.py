"""Day 9: right after the walk that makes the group arrive, Hoy (data.json) already says so (no need to open the map first)."""
from test_web_avisos_grupo import camina, m  # noqa: F401 - the fixture
from test_web_viaje_grupo import viajes_redondos  # noqa: F401 - autouse fixture: round trips


def test_hoy_muestra_la_llegada_del_grupo_al_guardar(m):  # noqa: F811
    assert m.elegir("cancun").status_code in (200, 303)
    camina(m, "Ana", 100)
    camina(m, "Beto", 100)
    camina(m, "Beto", 100)
    camina(m, "Carla", 24.5)   # 324.5: arrives
    for quien in ("Ana", "Beto", "Carla"):
        ui = m.cl[quien].get("/data.json").json()["ui"]
        tarjeta = ui["viajes_grupo"][0]
        assert tarjeta["estado"] == "llego", (quien, tarjeta.get("estado"), tarjeta.get("km"), tarjeta.get("falta"))
        # the route is 240 km: Carla's walk came after the arrival, so she put 0 km in and does not celebrate it
        assert bool(tarjeta.get("llegada")) == (quien != "Carla"), quien


def test_who_put_in_no_km_celebrates_nothing_the_group_won(m, monkeypatch):  # noqa: F811
    assert m.elegir("cancun").status_code in (200, 303)
    camina(m, "Ana", 100)
    camina(m, "Beto", 100)
    camina(m, "Beto", 100)
    camina(m, "Carla", 24.5)   # after the arrival: 0 km in the trip
    carla = lambda: m.cl["Carla"].get("/data.json").json()["ui"]   # noqa: E731
    assert carla()["novedades"] == [] and "llegada" not in carla()["viajes_grupo"][0]   # no garment, prize or arrival festejo for Carla
    from web import premios
    monkeypatch.setattr(premios, "zonas_sin_km", lambda *a: set())   # without the rule she would celebrate the group's garment
    assert carla()["novedades"] and carla()["novedades"][0]["zona"] == "yucatan"


def test_selector_tras_llegar_promete_lo_que_empieza_personal(web_ctx):
    from datetime import date
    from test_web_viaje import garmin
    from ayudas import crear_usuario
    from web import viaje_estado
    from web.modelos import Usuario
    uid = crear_usuario(web_ctx, "p@x.com")
    hoy = date(2026, 12, 1)
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        viaje_estado.empezar(db, u, "yucatan", "progreso", hoy)   # 30 km
        garmin(db, uid, "a", "2026-12-02", 40)
        assert viaje_estado.revisar(db, u, date(2026, 12, 3))["sobrante"] == 10.0
        promesa = viaje_estado.previa_cambio(db, u, "izamal", date(2026, 12, 3))
        assert promesa == {"km": 10.0, "guardados": 0.0}
        viaje_estado.elegir(db, u, "izamal", date(2026, 12, 3))
        assert viaje_estado.km_actual(db, u, viaje_estado.viaje_de(db, u)) == promesa["km"]


def test_selector_tras_llegar_promete_lo_que_empieza_grupo(m):  # noqa: F811
    from web import viaje_grupo as vg
    assert m.elegir("progreso").status_code in (200, 303)   # 35 km, walking not needed
    camina(m, "Ana", 30)
    camina(m, "Beto", 12)   # 42: arrives, 7 km left over
    hoy = m.cl["Ana"].get("/data.json").json()["generado"][:10]
    with m.ctx.sesiones() as db:
        from datetime import date
        promesa = vg.previa_cambio(db, m.gid, "yucatan", "izamal", date.fromisoformat(hoy))
    assert promesa is not None and promesa["km"] > 0
    api = m.ver("Ana").json()
    izamal = next(r for r in api["rutas"] if r["id"] == "izamal")
    assert izamal["llevaria"]["km"] == promesa["km"]
    assert "Empezarían con" in izamal["versiones"]["correr"]["mini"]
    assert m.elegir("izamal").status_code in (200, 303)
    despues = m.ver("Ana").json()
    assert despues["km"] == promesa["km"]


def test_incluye_lo_de_antes_solo_los_primeros_3_dias_de_la_ruta(m):  # noqa: F811
    assert m.elegir("progreso").status_code in (200, 303)   # 35 km
    camina(m, "Ana", 30)
    camina(m, "Beto", 12)   # arrives with 7 km left over
    assert m.elegir("izamal").status_code in (200, 303)   # the leftovers go into the new route

    def tarjeta():
        return m.cl["Beto"].get("/data.json").json()["ui"]["viajes_grupo"][0]
    assert tarjeta().get("mi_incluye", 0) > 0
    m.dia(23)   # 3 days later: still shown
    assert tarjeta().get("mi_incluye", 0) > 0
    m.dia(24)   # 4 days after the route began: gone
    assert "mi_incluye" not in tarjeta()


def test_tarjeta_del_grupo_dice_volver_a_pasar_si_la_siguiente_parada_es_donde_acaban_de_llegar(m):  # noqa: F811
    from web import viajes_orden
    assert m.elegir("campeche").status_code in (200, 303)   # 3 x 60 = 180 km, ends in Campeche
    for quien in ("Ana", "Beto", "Carla"):
        camina(m, quien, 62)   # 186: arrives, 6 km left over
    assert m.elegir("vuelta").status_code in (200, 303)   # its first stop is Campeche again (3 x 120 km: Campeche at 48)
    tarjeta = m.cl["Ana"].get("/data.json").json()["ui"]["viajes_grupo"][0]
    assert tarjeta["estado"] == "en_camino" and tarjeta["falta"]["lugar"] == "Campeche"
    assert tarjeta["falta"].get("repite") is True
    titular = viajes_orden.titular("en_camino", tarjeta, "es", "km", False)
    assert titular["post"] == "para volver a pasar por Campeche"


def test_la_pagina_del_grupo_dice_a_donde_van_y_enlaza_al_viaje(m):  # noqa: F811
    assert m.elegir("progreso").status_code in (200, 303)   # 35 km
    camina(m, "Ana", 20)
    html = m.cl["Ana"].get(f"/grupos/{m.gid}").text
    assert "Van rumbo a Progreso: faltan 15" in html and "para Progreso" in html
    assert f'href="/#viaje/g/{m.gid}"' in html


def test_silent_zones_look_at_the_km_put_in_the_group_trip_not_the_zone(monkeypatch):
    from web import premios
    # (tramo, zone, group id, km): 12 personal km in yucatan do not make up for 0 km in the group trip of that zone
    aportes = [(1, "yucatan", None, 12.0), (2, "yucatan", 7, 0.0), (3, "peru", None, 0.0), (4, "chile", 9, 5.0)]
    monkeypatch.setattr(premios, "_aportes", lambda db, uid: aportes)
    assert premios.zonas_sin_km(None, 1) == {"yucatan"}   # peru: no group trip, nothing to silence; chile: put km in
