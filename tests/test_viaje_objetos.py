"""Tu viaje: lo que el monito lleva de cada lugar de paso (`viaje/objetos.yaml`, `paso_de`, `ui.viaje.paso`)."""

import viaje as datos_viaje
from dashboard import validar
from ayudas import listo
from test_web_viaje_hoy import garmin, token, viaje


def _lugares_de_paso():
    """Ids de los lugares que son parada de en medio en alguna ruta (personal o de grupo)."""
    ids = set()
    for pais in datos_viaje.PAISES:
        d = datos_viaje.cargar(pais)
        for r in d["rutas"] + d["grupo"]:
            ids |= {p["id"] for p in r["paradas"][:-1]}
    return ids


def test_objetos_validos_y_con_lugar_de_en_medio():
    todos = datos_viaje.objetos()
    assert set(todos) == {"valladolid", "dzibilchaltun", "tixkokob", "delft", "rotterdam", "utrecht", "haarlem"}
    assert set(todos) <= _lugares_de_paso()   # un lugar que nunca es de en medio no se vería nunca
    assert all(len(x["dato"]) <= 90 and len(x["dato_en"]) <= 90 for x in todos.values())
    assert all(x["dato_en"] for x in todos.values())


def test_paso_de_es_el_ultimo_cruzado_y_no_cuenta_el_destino():
    ruta = datos_viaje.ruta_de("holanda", "kinderdijk")   # Delft 11, Róterdam 25, Kinderdijk 47
    assert datos_viaje.paso_de(ruta, 0) is None and datos_viaje.paso_de(ruta, 10.9) is None
    assert datos_viaje.paso_de(ruta, 11) == {"lugar": "delft", "objeto": "gorro", "donde": "cabeza", "dato": datos_viaje.objetos()["delft"]["dato"]}
    assert datos_viaje.paso_de(ruta, 30)["lugar"] == "rotterdam" and datos_viaje.paso_de(ruta, 30)["donde"] == "mano"
    assert datos_viaje.paso_de(ruta, 47)["lugar"] == "rotterdam"   # Kinderdijk es el destino: no cambia lo que lleva
    assert datos_viaje.paso_de(ruta, 30, "en")["dato"] == datos_viaje.objetos()["rotterdam"]["dato_en"]


def test_paso_de_en_el_regreso_usa_la_ruta_al_reves():
    from dashboard import viaje as v
    ruta = datos_viaje.ruta_de("holanda", "kinderdijk")
    _, vista = v.al_reves(datos_viaje.cargar("holanda")["inicio"], ruta)   # Róterdam a km 22, Delft a km 36
    assert datos_viaje.paso_de(vista, 10) is None
    assert datos_viaje.paso_de(vista, 22)["lugar"] == "rotterdam" and datos_viaje.paso_de(vista, 40)["lugar"] == "delft"


def test_validar_rechaza_un_paso_raro():
    bueno = {"objeto": "gorro", "donde": "cabeza", "dato": "hola"}
    assert validar._paso_vale(bueno)
    for malo in ({**bueno, "extra": 1}, {**bueno, "donde": "pie"}, {**bueno, "lugar": "delft"}, {**bueno, "objeto": "Gorro!"}, {**bueno, "dato": 3}, None):
        assert not validar._paso_vale(malo)


def test_ui_viaje_trae_paso_solo_con_algo_cruzado(web_ctx):
    uid, cl = listo(web_ctx)
    garmin(web_ctx, uid, "a", "2026-11-20", 5)
    assert cl.post("/api/viaje/elegir", data={"csrf": token(cl), "pais": "holanda", "ruta": "kinderdijk"}).status_code == 200
    assert "paso" not in viaje(cl)
    garmin(web_ctx, uid, "b", "2026-11-26", 12)   # pasa Delft (km 11)
    assert viaje(cl)["paso"]["objeto"] == "gorro"
    garmin(web_ctx, uid, "c", "2026-11-27", 15)   # 27 km: pasa Róterdam (km 25)
    p = viaje(cl)["paso"]
    assert (p["objeto"], p["donde"]) == ("cubo", "mano") and set(p) == {"objeto", "donde", "dato"} and "rotterdam" not in str(p).lower().replace("róterdam", "")


def test_api_viaje_trae_paso_solo_en_camino_y_con_algo_cruzado(web_ctx):
    uid, cl = listo(web_ctx)
    garmin(web_ctx, uid, "a", "2026-11-20", 5)
    assert "paso" not in cl.get("/api/viaje").json()
    assert cl.post("/api/viaje/elegir", data={"csrf": token(cl), "pais": "holanda", "ruta": "kinderdijk"}).status_code == 200
    assert "paso" not in cl.get("/api/viaje").json()
    garmin(web_ctx, uid, "b", "2026-11-26", 12)
    assert cl.get("/api/viaje").json()["paso"]["objeto"] == "gorro"


def test_pasaporte_trae_las_estampitas_y_se_ganan_al_pasar(web_ctx):
    uid, cl = listo(web_ctx)
    garmin(web_ctx, uid, "a", "2026-11-20", 5)
    e = cl.get("/api/viaje").json()["pasaporte"]["estampitas"]
    assert e["cuenta"] == "0 de 7" and [x["objeto"] for x in e["items"]] == ["torta", "muneca", "jipi", "gorro", "cubo", "waffle", "gorra"]
    assert not any(x["ganada"] for x in e["items"]) and all(set(x) == {"objeto", "donde", "ganada", "detalle"} for x in e["items"])   # sin ganar no hay postal
    assert "Delft" in e["items"][3]["detalle"] and "dato" not in str(e).lower()   # sin ganar solo dice cuándo se abre
    assert cl.post("/api/viaje/elegir", data={"csrf": token(cl), "pais": "holanda", "ruta": "kinderdijk"}).status_code == 200
    garmin(web_ctx, uid, "b", "2026-11-26", 30)   # pasa Delft y Róterdam
    e = cl.get("/api/viaje").json()["pasaporte"]["estampitas"]
    ganadas = {x["objeto"]: x for x in e["items"] if x["ganada"]}
    assert e["cuenta"] == "2 de 7" and set(ganadas) == {"gorro", "cubo"}
    assert "26 nov 2026" in ganadas["gorro"]["detalle"] and datos_viaje.objetos()["delft"]["dato"] in ganadas["gorro"]["detalle"]
    assert "delft" not in str({k: v for k, v in e.items() if k != "items"}).lower() and '"lugar"' not in str(e)
