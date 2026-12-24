"""Vestuario V3: `viste` en Hoy, mapa, grupo y pasaporte (cada quien lo suyo), el globito `paso` {cosa, nombre, dato} y sin estampitas ni piezas."""
import json
import re
from datetime import date

import pytest
import sqlalchemy as sa

import viaje as datos_viaje
from dashboard import validar
from dashboard import vestuario as motor
from dashboard import viaje as v
from web import vestuario
from web.modelos import PasoLugar, Usuario
from ayudas import listo
from test_web_viaje_grupo import Mundo, abandonar
from test_web_viaje_grupo_hoy import hoy
from test_web_viaje_hoy import garmin, token, viaje

D = date


def pasos(ctx, uid, zona, lugares, ruta="x", clave="p", fecha=D(2026, 11, 20)):
    with ctx.sesiones() as db:
        db.add_all(PasoLugar(usuario_id=uid, pais=zona, ruta=ruta, clave=clave, lugar=l, fecha=fecha) for l in lugares)
        db.commit()


def sentencias(ctx, f):
    n = []
    g = lambda conn, cursor, statement, *a: n.append(statement)   # noqa: E731
    sa.event.listen(ctx.motor, "before_cursor_execute", g)
    try:
        f()
    finally:
        sa.event.remove(ctx.motor, "before_cursor_execute", g)
    return n


# --- paso (el globito) -------------------------------------------------------------------------------------------------------
def test_paso_es_la_cosa_del_ultimo_lugar_cruzado_y_el_destino_tambien_cuenta():
    ruta = datos_viaje.ruta_de("holanda", "kinderdijk")   # Delft 9, Róterdam 21, Kinderdijk 40
    assert motor.paso("holanda", ruta, 0) is None and motor.paso("holanda", ruta, 8.9) is None
    p = motor.paso("holanda", ruta, 9)
    assert p == {"cosa": "bufanda_delft", "nombre": "Bufanda azul de Delft", "dato": datos_viaje.vestuario("holanda")["lugares"]["delft"]["dato"],
                 "lugar": "Delft"}
    assert motor.paso("holanda", ruta, 30)["cosa"] == "mochila_cubo"
    assert motor.paso("holanda", ruta, 40)["cosa"] == "zuecos"   # el destino da cosa (y hay sello y escena)
    en = motor.paso("holanda", ruta, 30, "en")
    assert en["dato"] == datos_viaje.vestuario("holanda")["lugares"]["rotterdam"]["dato_en"] and en["nombre"] == "Cube backpack"


def test_paso_lugar_es_el_nombre_de_la_tarjeta():
    from web.viaje_estado import lugares_de
    pais = datos_viaje.cargar("holanda")
    ruta = datos_viaje.ruta_de("holanda", "kinderdijk")
    for idioma in ("es", "en"):
        nombres = [x["nombre"] for x in lugares_de(pais["inicio"], ruta, "holanda", 30, idioma)]
        p = motor.paso("holanda", ruta, 30, idioma)
        assert p["lugar"] in nombres and p["lugar"] != "rotterdam"


def test_paso_en_el_regreso_no_da_nada():
    ruta = datos_viaje.ruta_de("holanda", "kinderdijk")
    _, vista = v.al_reves(datos_viaje.cargar("holanda")["inicio"], ruta)
    assert motor.paso("holanda", vista, 40, sentido="regreso") is None


def test_validar_paso_y_viste():
    bueno = {"cosa": "bufanda_delft", "nombre": "Bufanda", "dato": "hola"}
    assert validar._paso_vale(bueno) and validar._paso_vale({**bueno, "lugar": "Delft"})
    for malo in ({**bueno, "extra": 1}, {**bueno, "lugar": 3}, {**bueno, "otro": "delft"}, {**bueno, "cosa": "Bufanda!"}, {**bueno, "dato": 3}, {"objeto": "gorro", "donde": "cabeza", "dato": "x"}, None):
        assert not validar._paso_vale(malo)
    assert validar._viste_vale(["jade", "lentes_sol"])
    for malo in ([], ["jade", "jade"], ["Jade"], "jade", [3], ["a"], ["x" * 17], [f"cosa{'a' * i}" for i in range(31)], None):
        assert not validar._viste_vale(malo)


# --- web/vestuario.py --------------------------------------------------------------------------------------------------------
def test_de_persona_y_de_varias_usan_la_zona_y_una_sola_consulta(web_ctx):
    uid, _ = listo(web_ctx)
    with web_ctx.sesiones() as db:
        otros = [db.get(Usuario, uid)]
        for i in range(4):
            u = Usuario(correo=f"u{i}@x.com", nombre="U", apellido="P")
            db.add(u)
            otros.append(u)
        db.commit()
        ids = [u.id for u in otros]
    pasos(web_ctx, ids[0], "holanda", ["delft", "rotterdam"], clave="p")
    pasos(web_ctx, ids[0], "yucatan", ["valladolid"], clave="g3")   # otra zona: no cuenta en Holanda
    pasos(web_ctx, ids[1], "holanda", ["delft"], clave="g3")   # lo ganado en un viaje de grupo cuenta igual
    with web_ctx.sesiones() as db:
        assert vestuario.de_persona(db, ids[0], "holanda") == ["bufanda_delft", "mochila_cubo"]   # en el orden de las ranuras
        assert vestuario.de_persona(db, ids[0], "yucatan") == ["guayabera"]
        assert vestuario.de_persona(db, ids[2], "holanda") == [] and vestuario.de_persona(db, ids[0], None) == []
        n = sentencias(web_ctx, lambda: vestuario.de_varias(db, ids, "holanda"))
        assert len(n) == 2   # lo ganado y lo elegido: dos consultas para todo el grupo, no una por persona
        assert vestuario.de_varias(db, ids, "holanda") == {ids[0]: ["bufanda_delft", "mochila_cubo"], ids[1]: ["bufanda_delft"]}
        assert len(sentencias(web_ctx, lambda: vestuario.de_varias(db, ids, None))) == 0
        assert set(vestuario.de_zonas(db, ids[0], datos_viaje.PAISES)) == {"holanda", "yucatan"}
        assert len(sentencias(web_ctx, lambda: vestuario.de_varias(db, ids, "holanda"))) == 2


# --- personal ----------------------------------------------------------------------------------------------------------------
def test_ui_viaje_y_api_traen_viste_y_paso_solo_con_algo_ganado(web_ctx):
    uid, cl = listo(web_ctx)
    garmin(web_ctx, uid, "a", "2026-11-20", 5)
    assert cl.post("/api/viaje/elegir", data={"csrf": token(cl), "pais": "holanda", "ruta": "kinderdijk"}).status_code == 200
    for x in (viaje(cl), cl.get("/api/viaje").json()):
        assert "viste" not in x and "paso" not in x and "piezas" not in x
    garmin(web_ctx, uid, "b", "2026-11-26", 12)   # pasa Delft (km 9)
    for x in (viaje(cl), cl.get("/api/viaje").json()):
        assert x["viste"] == ["bufanda_delft"] and x["paso"]["cosa"] == "bufanda_delft" and set(x["paso"]) - {"nuevo"} == {"cosa", "nombre", "dato", "lugar"}
    garmin(web_ctx, uid, "c", "2026-11-27", 15)   # 27 km: pasa Róterdam (km 21)
    u = viaje(cl)
    assert u["viste"] == ["bufanda_delft", "mochila_cubo"] and u["paso"]["cosa"] == "mochila_cubo" and u["paso"]["nombre"] == "Mochila cubo"
    assert "rotterdam" not in json.dumps(u).lower().replace("róterdam", "") and not re.search(r"\d{4}-\d{2}", json.dumps(u))
    # mirar otro país no lo lleva
    assert "viste" not in cl.get("/api/viaje?pais=yucatan").json() and "paso" not in cl.get("/api/viaje?pais=yucatan").json()


def test_paso_en_ingles_y_sin_estampitas_en_el_pasaporte(web_ctx):
    uid, cl = listo(web_ctx)
    garmin(web_ctx, uid, "a", "2026-11-20", 5)
    assert cl.post("/api/viaje/elegir", data={"csrf": token(cl), "pais": "holanda", "ruta": "kinderdijk"}).status_code == 200
    garmin(web_ctx, uid, "b", "2026-11-26", 12)
    p = cl.get("/api/viaje", headers={"Accept-Language": "en"}).json()["paso"]
    assert p["nombre"] == "Delft blue scarf" and p["dato"] == datos_viaje.vestuario("holanda")["lugares"]["delft"]["dato_en"]
    d = cl.get("/api/viaje").json()
    assert "estampitas" not in d["pasaporte"] and all("estampitas" not in s for h in d["pasaporte"]["hojas"] for s in h["sellos"])


def test_un_viaje_ya_llegado_y_sin_ruta_el_monito_de_hoy_lleva_lo_de_su_zona(web_ctx):
    uid, cl = listo(web_ctx)
    pasos(web_ctx, uid, "yucatan", ["valladolid"], clave="g2")   # ganado en un viaje de grupo (otra zona que la del viaje personal): no se mezcla
    garmin(web_ctx, uid, "a", "2026-11-20", 5)
    assert cl.post("/api/viaje/elegir", data={"csrf": token(cl), "pais": "holanda", "ruta": "kinderdijk"}).status_code == 200
    garmin(web_ctx, uid, "b", "2026-11-26", 12)
    assert viaje(cl)["viste"] == ["bufanda_delft"]   # lo de Yucatán no sale en Holanda


# --- grupo -------------------------------------------------------------------------------------------------------------------
@pytest.fixture
def m(web_ctx):
    return Mundo(web_ctx)


def test_cada_quien_lleva_lo_suyo_en_la_tarjeta_del_grupo_en_el_mapa_y_en_los_monitos(m):
    assert m.elegir("kinderdijk", pais="holanda").status_code == 200   # 3 people: Delft km 27, Róterdam km 63
    pasos(m.ctx, m.ids["Carla"], "holanda", ["leiden"], clave="p")   # algo suyo, de un viaje personal
    m.corre("Ana", 21, 30.0)   # sola cruza Delft
    m.corre("Beto", 22, 36.0)   # juntos 66 km: cruzan Róterdam (Beto and Carla ran nothing: no minimum km, the places are theirs too)
    [t] = hoy(m, "Carla")
    assert t["paso"]["cosa"] == "mochila_cubo" and set(t["paso"]) - {"nuevo"} == {"cosa", "nombre", "dato", "lugar"}   # el de quien mira
    assert sorted(map(tuple, (c.get("viste", []) for c in t["corredores"]))) == [("bufanda_delft", "lentes_redondos", "mochila_cubo"), ("bufanda_delft", "mochila_cubo"), ("bufanda_delft", "mochila_cubo")]
    assert not any("viajes_grupo" in x for x in validar.problemas({"ui": {"viajes_grupo": [t]}}))
    assert "piezas" not in t and "viste" not in t   # lo de cada quien va en su cabecita, no arriba
    d = m.ver("Carla").json()
    assert d["paso"]["cosa"] == "mochila_cubo" and "piezas" not in d and "viste" not in d
    pel = next(r for r in d["rutas"] if r["en_curso"])["vista"]["peloton"]["corredores"]
    assert sorted(map(tuple, (c.get("viste", []) for c in pel))) == [("bufanda_delft", "lentes_redondos", "mochila_cubo"), ("bufanda_delft", "mochila_cubo"), ("bufanda_delft", "mochila_cubo")]
    assert next(c for c in pel if c["yo"])["viste"] == ["bufanda_delft", "lentes_redondos", "mochila_cubo"]
    mon = m.cl["Beto"].get(f"/api/grupos/{m.gid}").json()["monitos"]
    assert {x["nombre"]: x.get("viste") for x in mon} == {"Ana": ["bufanda_delft", "mochila_cubo"], "Beto": ["bufanda_delft", "mochila_cubo"], "Carla": ["bufanda_delft", "lentes_redondos", "mochila_cubo"]}
    assert all("paso" not in x and "piezas" not in x for x in mon)
    texto = json.dumps([t, d, mon])   # nada de fechas ni ids de lugar de nadie
    assert not re.search(r"\d{4}-\d{2}-\d{2}", texto) and '"delft"' not in texto and '"rotterdam"' not in texto and '"leiden"' not in texto


def test_el_paso_de_grupo_es_solo_de_quien_mira_y_antes_de_cruzar_no_hay(m):
    m.elegir("kinderdijk", pais="holanda")
    m.corre("Ana", 21, 5.0)
    assert "paso" not in hoy(m)[0] and "paso" not in m.ver().json() and all("viste" not in c for c in hoy(m)[0]["corredores"])
    m.corre("Ana", 22, 25.0)   # 30 km: Delft (27)
    assert hoy(m, "Beto")[0]["paso"]["cosa"] == "bufanda_delft"


def test_grupo_sin_ruta_sale_sin_nada(m):
    m.elegir("kinderdijk", pais="holanda")
    m.corre("Ana", 21, 30.0)
    m.ver()
    assert any(x.get("viste") for x in m.cl["Ana"].get(f"/api/grupos/{m.gid}").json()["monitos"])   # Ana corrió 30 km
    assert abandonar(m, "kinderdijk").status_code == 200
    assert all("viste" not in x for x in m.cl["Ana"].get(f"/api/grupos/{m.gid}").json()["monitos"])   # sin ruta: monito sin nada


def test_las_consultas_de_viste_no_crecen_con_los_miembros(m):
    m.elegir("kinderdijk", pais="holanda")
    m.corre("Ana", 21, 30.0)
    m.ver()
    pocas = len([s for s in sentencias(m.ctx, lambda: m.ver()) if "pasos_lugar" in s and "SELECT" in s])
    with m.ctx.sesiones() as db:
        for i in range(6):
            m.nuevo(db, f"Extra{i}")
        db.commit()
    muchas = len([s for s in sentencias(m.ctx, lambda: m.ver()) if "pasos_lugar" in s and "SELECT" in s])
    assert pocas == muchas
    m.cl["Ana"].get(f"/api/grupos/{m.gid}")   # the members' one-time silent prize revision (premios.estrenar) happens on the first group page
    assert len([s for s in sentencias(m.ctx, lambda: m.cl["Ana"].get(f"/api/grupos/{m.gid}")) if "pasos_lugar" in s and "SELECT" in s]) == 1
