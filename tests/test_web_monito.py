"""Vestuario V4: `GET /api/monito` («Mi monito»): solo la propia persona, lista blanca, estados, `falta` solo para el siguiente lugar, `completo`, pocas consultas;
y la bandera `completo` de cada hoja del pasaporte."""
import json
import re
from datetime import date

import sqlalchemy as sa

import viaje as datos_viaje
from dashboard import validar
from web.modelos import PasoLugar
from ayudas import listo
from test_web_viaje_hoy import garmin, token

D = date

CLAVES = {"zona", "titulo", "zonas", "viste", "cuenta", "completo", "lleva", "cosas", "foto", "reloj", "bailes", "baile"}   # + "mascota" solo si ya se ganó (tests/test_web_monito_bailes.py)
CLAVES_COSA = {"id", "nombre", "lugar", "estado", "dato", "fecha", "mejora_de", "gana", "falta", "ranura"}


def pasos(ctx, uid, zona, lugares, fecha=D(2026, 11, 20), clave="p"):
    with ctx.sesiones() as db:
        db.add_all(PasoLugar(usuario_id=uid, pais=zona, ruta="x", clave=clave, lugar=l, fecha=fecha) for l in lugares)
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


def api(cl, zona=None, **h):
    return cl.get("/api/monito" + (f"?zona={zona}" if zona else ""), headers=h)


# --- privacidad --------------------------------------------------------------------------------------------------------------
def test_sin_sesion_no_hay_nada_y_no_existe_en_el_sitio_del_coach(web_ctx):
    assert web_ctx.cliente().get("/api/monito").status_code == 401
    uid, cl = listo(web_ctx)
    assert api(cl).status_code == 200
    assert cl.get(f"/a/{uid}/api/monito").status_code == 404   # sin ruta para el coach
    assert "no-store" in api(cl).headers["cache-control"]


def test_sin_nada_ganado_ni_viaje_sale_vacio(web_ctx):
    uid, cl = listo(web_ctx)
    d = api(cl).json()
    assert d["zona"] is None and d["zonas"] == [] and d["cosas"] == [] and d["viste"] == [] and d["completo"] is False
    assert d["lleva"] == "Tu monito todavía no lleva nada"


# --- contenido ---------------------------------------------------------------------------------------------------------------
def test_estados_orden_de_la_ruta_y_lista_blanca(web_ctx):
    uid, cl = listo(web_ctx)
    pasos(web_ctx, uid, "camino_primitivo", ["grado", "salas"])   # el bastón y su cinta roja
    d = api(cl).json()
    assert set(d) == CLAVES and d["zona"] == "camino_primitivo" and d["zonas"] == [{"id": "camino_primitivo", "nombre": "Camino de Santiago"}]
    cat = datos_viaje.vestuario("camino_primitivo")
    orden = [c for c, x in sorted(cat["cosas"].items(), key=lambda kv: kv[1]["orden"])]
    assert [x["id"] for x in d["cosas"]] == orden   # el orden del catálogo (el de la ruta)
    por = {x["id"]: x for x in d["cosas"]}
    assert all(set(x) <= CLAVES_COSA for x in d["cosas"])
    assert por["baston"]["estado"] == "puesta" and por["cinta_roja"]["estado"] == "puesta" and d["viste"] == ["baston", "cinta_roja"]
    assert por["cinta_roja"]["mejora_de"] == "Mejora de tu bastón" and por["baston"]["fecha"] == "20 nov 2026" and "gana" not in por["baston"]
    caja = [x for x in d["cosas"] if x["estado"] == "candado"]
    assert caja and all("fecha" not in x and x["gana"].startswith("Se gana en ") and "falta" not in x for x in caja)
    assert d["cuenta"] == f"2 de {len(orden)}" and d["completo"] is False and d["lleva"] == "Tu monito lleva bastón y cinta roja"
    assert por["baston"]["dato"] == cat["lugares"]["grado"]["dato"]
    texto = json.dumps(d)
    assert '"grado"' not in texto and '"salas"' not in texto and not re.search(r"\d{4}-\d{2}", texto)   # nunca ids de lugar ni fechas crudas


def test_guardada_cuando_otra_mas_nueva_ocupa_su_ranura_y_en_ingles(web_ctx):
    uid, cl = listo(web_ctx)
    pasos(web_ctx, uid, "yucatan", ["valladolid"], fecha=D(2026, 11, 1))
    pasos(web_ctx, uid, "yucatan", ["izamal"], fecha=D(2026, 11, 2))
    cat = datos_viaje.vestuario("yucatan")["lugares"]
    mismas = [c for c in (cat["valladolid"], cat["izamal"])]
    d = api(cl, "yucatan").json()
    por = {x["id"]: x for x in d["cosas"]}
    if mismas[0]["ranura"] == mismas[1]["ranura"]:
        assert por[mismas[0]["cosa"]]["estado"] == "guardada" and por[mismas[1]["cosa"]]["estado"] == "puesta"
    assert {x["estado"] for x in d["cosas"] if x["id"] in (mismas[0]["cosa"], mismas[1]["cosa"])} <= {"puesta", "guardada"}
    en = api(cl, "yucatan", **{"Accept-Language": "en"}).json()
    assert en["lleva"].startswith("Your monito is wearing") and en["cuenta"].split(" of ")[0] == "2"
    assert next(x for x in en["cosas"] if x["estado"] == "candado")["gana"].startswith("You earn it in ")


def test_zona_rara_cae_a_la_primera_con_cosas_y_los_chips_son_las_empezadas(web_ctx):
    uid, cl = listo(web_ctx)
    pasos(web_ctx, uid, "holanda", ["delft"])
    pasos(web_ctx, uid, "yucatan", ["valladolid"])
    d = api(cl, "zzz").json()
    assert d["zona"] == "yucatan" and [z["id"] for z in d["zonas"]] == ["yucatan", "holanda"]   # el orden de los países; la rara cae a la primera
    assert api(cl, "holanda").json()["zona"] == "holanda" and api(cl, "camino_primitivo").json()["zona"] == "yucatan"   # sin empezar el Camino: no cuenta
    assert api(cl, "holanda").json()["viste"] == ["bufanda_delft"]


def test_falta_solo_para_el_siguiente_lugar_de_la_ruta_en_curso(web_ctx):
    uid, cl = listo(web_ctx)
    garmin(web_ctx, uid, "a", "2026-11-20", 5)
    assert cl.post("/api/viaje/elegir", data={"csrf": token(cl), "pais": "holanda", "ruta": "kinderdijk"}).status_code == 200
    d = api(cl).json()   # sin nada ganado todavía, pero con su viaje en camino: la zona sale
    assert d["zona"] == "holanda" and d["viste"] == [] and d["cuenta"].startswith("0 de ") and d["completo"] is False
    con = [x for x in d["cosas"] if "falta" in x]
    assert len(con) == 1 and con[0]["lugar"] == "Delft" and re.fullmatch(r"Te faltan \d+(\.\d)? km", con[0]["falta"]) and con[0]["estado"] == "candado"
    garmin(web_ctx, uid, "b", "2026-11-26", 12)   # pasa Delft (km 11): ahora el siguiente es Róterdam
    d = api(cl).json()
    assert [x["lugar"] for x in d["cosas"] if "falta" in x] == ["Róterdam"] and d["viste"] == ["bufanda_delft"]
    assert next(x for x in d["cosas"] if x["id"] == "bufanda_delft")["estado"] == "puesta"
    pasos(web_ctx, uid, "yucatan", ["valladolid"])
    otra = api(cl, "yucatan").json()
    assert otra["zona"] == "yucatan" and "falta" not in json.dumps(otra["cosas"])   # otra zona: sin viaje en curso, sin falta


def test_vestuario_completo_y_la_hoja_del_pasaporte(web_ctx):
    uid, cl = listo(web_ctx)
    cat = datos_viaje.vestuario("holanda")
    pasos(web_ctx, uid, "holanda", list(cat["lugares"])[:-1])
    d = api(cl, "holanda").json()
    assert d["completo"] is False and "Vestuario" not in json.dumps(d)
    hoja = lambda: next(h for h in cl.get("/api/viaje").json()["pasaporte"]["hojas"] if h["pais"] == "holanda")   # noqa: E731
    assert hoja()["completo"] is False
    pasos(web_ctx, uid, "holanda", [list(cat["lugares"])[-1]])
    d = api(cl, "holanda").json()
    assert d["completo"] is True and d["cuenta"] == f"{len(cat['cosas'])} de {len(cat['cosas'])}" and all(x["estado"] != "candado" for x in d["cosas"])
    assert hoja()["completo"] is True
    assert all(h["completo"] is False for h in cl.get("/api/viaje").json()["pasaporte"]["hojas"] if h["pais"] != "holanda")


def test_consultas_acotadas_no_crecen_con_las_cosas(web_ctx):
    uid, cl = listo(web_ctx)
    api(cl)
    pocas = len(sentencias(web_ctx, lambda: api(cl)))
    pasos(web_ctx, uid, "holanda", list(datos_viaje.vestuario("holanda")["lugares"]))
    pasos(web_ctx, uid, "yucatan", list(datos_viaje.vestuario("yucatan")["lugares"]))
    muchas = len(sentencias(web_ctx, lambda: api(cl, "holanda")))
    assert muchas <= pocas + 6 and muchas <= 24   # (los premios de la zona, B4, suman un grupo fijo de consultas) tener muchas cosas no agrega consultas (nada por cosa)
    assert len([s for s in sentencias(web_ctx, lambda: api(cl, "holanda")) if "pasos_lugar" in s and "SELECT" in s and "min(" in s.lower()]) == 1   # lo ganado, una sola vez (ya no una por cosa)


def test_validar_acepta_la_zona_y_la_rechaza_rara():
    assert validar._zona_vale("camino_primitivo") and validar._zona_vale("holanda")
    for mala in ("", "Holanda", "x", "a" * 21, None, 3, "../x"):
        assert not validar._zona_vale(mala)
