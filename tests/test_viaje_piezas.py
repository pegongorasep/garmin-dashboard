"""Tu viaje, Camino C3: las piezas que se suman (`viaje/objetos.yaml`, `piezas_de`, `piezas` en la API y en Hoy)."""
import viaje as datos_viaje
from dashboard import validar
from dashboard import viaje as v
from ayudas import listo
from test_web_viaje_grupo import Mundo
from test_web_viaje_hoy import garmin, token, viaje

ORDEN = ["baston", "botas", "mochila", "calabaza", "sombrero", "capa", "concha"]


def test_catalogo_de_piezas_y_objetos_de_siempre_intactos():
    p = datos_viaje.piezas()
    assert list(p) == ["grado", "tineo", "fonsagrada", "cadavo", "san_romao", "melide", "arzua", "fisterra"]
    assert [x["pieza"] for x in p.values()] == [*ORDEN, "concha_oro"]
    assert all(x["dato"] and x["dato_en"] and len(x["dato"]) <= 100 for x in p.values())
    assert not set(p) & set(datos_viaje.objetos())   # las piezas no son estampitas
    assert datos_viaje.con_piezas("camino_primitivo") and not datos_viaje.con_piezas("yucatan") and not datos_viaje.con_piezas("holanda")


def test_piezas_de_orden_acumula_y_concha_oro():
    p = datos_viaje.piezas()
    assert v.piezas_de([], p) == [] and v.piezas_de(["oviedo", "salas"], p) == []
    assert v.piezas_de(["tineo", "grado"], p) == ["baston", "botas"]   # el orden es el del catálogo, no el de llegada
    assert v.piezas_de(["grado", "grado", "tineo"], p) == ["baston", "botas"]
    assert v.piezas_de([x for x in p if x != "fisterra"], p) == ORDEN
    assert v.piezas_de(p, p) == [*ORDEN, "concha_oro"]


def test_cruzados_cuenta_el_destino_al_llegar():
    r = datos_viaje.ruta_de("camino_primitivo", "salas")
    assert v.cruzados(r, 24.9) == [] and v.cruzados(r, 25) == ["grado"] and v.cruzados(r, 47) == ["grado", "salas"]


def test_paso_de_en_el_camino_sirve_al_globito_con_la_ultima_pieza():
    ruta = datos_viaje.ruta_de("camino_primitivo", "lugo")
    assert datos_viaje.paso_de(ruta, 24) is None
    p = datos_viaje.paso_de(ruta, 70)
    assert (p["lugar"], p["objeto"], p["donde"]) == ("tineo", "botas", "pieza") and p["dato"] == datos_viaje.piezas()["tineo"]["dato"]
    assert validar._paso_vale({k: p[k] for k in ("objeto", "donde", "dato")})


def test_validar_piezas():
    assert validar._piezas_valen(["baston", "concha_oro"])
    for malo in ([], ["baston", "baston"], ["Baston"], "baston", [3], ["grado/1"], None):
        assert not validar._piezas_valen(malo)


def test_ui_viaje_y_api_trae_piezas_solo_en_el_camino(web_ctx):
    uid, cl = listo(web_ctx)
    garmin(web_ctx, uid, "a", "2026-11-20", 5)
    assert cl.post("/api/viaje/elegir", data={"csrf": token(cl), "pais": "camino_primitivo", "ruta": "lugo"}).status_code == 200
    assert "piezas" not in viaje(cl) and "piezas" not in cl.get("/api/viaje").json()
    garmin(web_ctx, uid, "b", "2026-11-26", 70)   # Grado (25) y Tineo (66)
    for x in (viaje(cl), cl.get("/api/viaje").json()):
        assert x["piezas"] == ["baston", "botas"] and x["paso"]["objeto"] == "botas"
    assert validar._piezas_valen(viaje(cl)["piezas"])
    # lo ganado en el Camino no se cuela en otro país
    assert "piezas" not in cl.get("/api/viaje?pais=yucatan").json()   # mirar otro país no las lleva


def test_viaje_de_grupo_fuera_del_camino_no_trae_piezas(web_ctx):
    m = Mundo(web_ctx)
    assert "piezas" not in m.elegir("progreso").json()
    m.corre("Ana", 21, 20.0)
    assert "piezas" not in m.ver("Beto").json()
    assert all("piezas" not in x for x in m.cl["Beto"].get(f"/api/grupos/{m.gid}").json()["monitos"])


def test_viaje_de_grupo_trae_las_piezas_de_lo_que_cruzo_el_grupo(web_ctx):
    m = Mundo(web_ctx)
    r = m.elegir("santiago", pais="camino_primitivo")
    assert r.status_code == 200 and "piezas" not in r.json()
    m.corre("Ana", 21, 30.0)
    m.corre("Beto", 22, 40.0)   # 70 km: Grado y Tineo
    assert m.ver("Carla").json()["piezas"] == ["baston", "botas"]
    mon = m.cl["Beto"].get(f"/api/grupos/{m.gid}").json()["monitos"]
    assert mon and all(x["piezas"] == ["baston", "botas"] for x in mon)
