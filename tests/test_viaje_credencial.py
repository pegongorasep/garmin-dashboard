"""Tu viaje, Camino C5: la credencial del peregrino, la Compostela y la Fisterrana en el pasaporte."""
import sqlalchemy as sa

from ayudas import listo
from test_web_viaje_grupo import Mundo
from test_web_viaje_hoy import garmin, token
from web import viaje as web_viaje
from web.modelos import PasoLugar


def camino(cl, ruta="lugo"):
    assert cl.post("/api/viaje/elegir", data={"csrf": token(cl), "pais": "camino_primitivo", "ruta": ruta}).status_code == 200


def hoja(d, pais="camino_primitivo"):
    return next(h for h in d["pasaporte"]["hojas"] if h["pais"] == pais)


def test_credencial_cuenta_orden_fechas_y_sin_ids(web_ctx):
    uid, cl = listo(web_ctx)
    garmin(web_ctx, uid, "a", "2026-11-20", 5)
    camino(cl)
    garmin(web_ctx, uid, "b", "2026-11-26", 70)   # Grado (25) y Tineo (66)
    h = hoja(cl.get("/api/viaje").json())
    c = h["credencial"]
    assert [x["nombre"] for x in c["casillas"]][:5] == ["Oviedo", "Grado", "Salas", "Tineo", "Pola de Allande"] and len(c["casillas"]) == 17
    assert c["casillas"][-1]["nombre"] == "Fisterra" and c["cuenta"] == "4 de 17"   # Oviedo (salida), Grado, Salas y Tineo
    f = {x["nombre"]: x["fecha"] for x in c["casillas"]}
    assert f["Oviedo"] and f["Grado"] == "26 nov" and f["Tineo"] == "26 nov" and f["Salas"] == "26 nov" and f["Lugo"] is None
    assert {"compostela", "fisterrana"}.isdisjoint(h)
    sellos = [x for x in c["casillas"] if x["fecha"]]
    assert all(x["dice"].startswith(x["nombre"]) for x in c["casillas"]) and all(0 <= x["tinta"] <= 3 for x in c["casillas"])
    texto = str(c)
    assert not any(i in texto for i in ("pola_allande", "san_romao", "oviedo", "fisterra'")) and sellos
    assert "credencial" not in hoja(cl.get("/api/viaje").json(), "yucatan") and "credencial" not in hoja(cl.get("/api/viaje").json(), "holanda")


def test_compostela_solo_al_llegar_a_santiago_y_fisterrana_a_fisterra(web_ctx):
    uid, cl = listo(web_ctx)
    garmin(web_ctx, uid, "a", "2026-11-20", 5)
    camino(cl, "fisterra")
    garmin(web_ctx, uid, "b", "2026-11-26", 320)   # pasa por Santiago (313)
    h = hoja(cl.get("/api/viaje").json())
    assert set(h) >= {"credencial", "compostela"} and "fisterrana" not in h
    c = h["compostela"]
    assert (c["nombre"], c["km"]) == ("Ana Prueba", 313) and c["hasta"] == "26 nov 2026" and c["desde"] and "313" in c["texto"] and "Oviedo" in c["texto"]
    assert set(c) == {"nombre", "km", "desde", "hasta", "texto"}
    garmin(web_ctx, uid, "c", "2026-11-27", 90)    # 410: Fisterra (400)
    h = hoja(cl.get("/api/viaje").json())
    assert h["fisterrana"]["km"] == 400 and h["fisterrana"]["hasta"] == "27 nov 2026" and h["compostela"]["hasta"] == "26 nov 2026"
    assert h["credencial"]["cuenta"] == "17 de 17"
    en = cl.get("/api/viaje", headers={"Accept-Language": "en"}).json()
    assert hoja(en)["credencial"]["casillas"][0]["nombre"] == "Oviedo"


def test_compostela_es_de_quien_mira_y_no_sale_a_otros(web_ctx):
    m = Mundo(web_ctx)
    assert m.elegir("santiago", pais="camino_primitivo").status_code == 200
    m.corre("Ana", 21, 320.0)
    for quien in ("Ana", "Beto"):
        h = hoja(m.ver(quien).json())
        assert h["credencial"]["casillas"][0]["nombre"] == "Oviedo"
    ana, beto = (hoja(m.ver(q).json()) for q in ("Ana", "Beto"))
    assert ana["compostela"]["nombre"] == "Ana P" and "compostela" not in beto and beto["credencial"]["cuenta"].startswith("1 de")
    assert "Beto" not in str(ana) and "Ana" not in str(beto)   # nada de otros miembros


def test_credencial_una_sola_consulta_extra(web_ctx):
    uid, cl = listo(web_ctx)
    garmin(web_ctx, uid, "a", "2026-11-20", 5)
    camino(cl)
    garmin(web_ctx, uid, "b", "2026-11-26", 70)

    from fastapi import Request
    consultas = []
    with web_ctx.sesiones() as db:
        usuario = db.get(web_viaje.Usuario, uid)
        req = Request({"type": "http", "headers": [], "state": {}})
        req.state.idioma = "es"
        req.state.t = lambda k, **v: k
        pais = web_viaje.datos_viaje.cargar("camino_primitivo")
        sa.event.listen(db.get_bind(), "before_cursor_execute", lambda *a: consultas.append(a[2]))
        web_viaje._credencial(db, req, usuario, "camino_primitivo", pais, web_viaje.fechas_de_paso(db, usuario))
    assert len([q for q in consultas if "viaje_tramos" in q]) == 1 and len(consultas) == 2   # fechas_de_paso (ya existía) + el primer tramo


def test_fechas_de_paso_guarda_todos_los_lugares(web_ctx):
    uid, cl = listo(web_ctx)
    garmin(web_ctx, uid, "a", "2026-11-20", 5)
    camino(cl)
    garmin(web_ctx, uid, "b", "2026-11-26", 50)
    cl.get("/api/viaje")   # al mirar se anotan los lugares cruzados
    with web_ctx.sesiones() as db:
        assert {x for x in db.scalars(sa.select(PasoLugar.lugar))} == {"grado", "salas"}
        assert set(web_viaje.fechas_de_paso(db, db.get(web_viaje.Usuario, uid))) == {"grado", "salas"}
