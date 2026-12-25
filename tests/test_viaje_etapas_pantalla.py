"""B3 (docs/PLAN_VIAJES_EN_ORDEN.md): what the screens of an ordered trip need in the JSON: pieces, the Hoy card of the current piece, the map,
the lengths to start with. The rules of the stages are in `test_viaje_etapas.py`."""
import pytest

from viaje import orden
from web import viaje_estado, viaje_etapas
from web.modelos import Usuario
from test_viaje_etapas import D0, ORDEN, ZONA, correr, elegir, persona, sola


def estado(cl, **kw):
    return elegir(cl, **kw).json()["orden"]["viajes"][0]


def test_pieces_end_in_a_goal_and_cover_every_stage():
    piezas = orden.pieces(ZONA)
    assert [p[-1] for p in piezas] == [s["id"] for s in orden.load(ZONA)["stages"] if s["goal"]]
    assert [s for p in piezas for s in p] == ORDEN


def test_the_json_has_pieces_the_map_and_the_lengths_to_start_with(web_ctx):
    uid, cl = persona(web_ctx)
    e = estado(cl)
    assert [p["etapas"] for p in e["piezas"]] == orden.pieces(ZONA) and e["pieza_actual"] == 0
    assert e["piezas"][0]["meta"] == {"id": "bc_catavina", "nombre": "Cataviña"}
    assert e["piezas"][0]["km"] == round(sum(sola(s) for s in ORDEN[:3]), 1)
    assert [x["pieza"] for x in e["etapas"]] == [0, 0, 0, 1, 1, 1, 2, 3, 3] or len({x["pieza"] for x in e["etapas"]}) == 4
    assert e["mapa"]["inicio"]["nombre"] == "Tijuana" and len(e["mapa"]["costa"]) >= 3
    assert e["largos"] == {"correr": 36.3, "caminar": 18.2}
    assert e["etapas"][0]["salida"]["dibujo"]
    assert e["etapas"][1]["largos"] == {"correr": round(sola(ORDEN[1]), 1), "caminar": round(sola(ORDEN[1], True), 1)}
    assert e["etapas"][0]["version_etapa"] == "correr"


def test_the_hoy_card_is_the_current_piece_from_its_start_to_its_goal(web_ctx):
    uid, cl = persona(web_ctx)
    e = estado(cl)
    hoy = e["hoy"]
    assert hoy["estado"] == "en_camino" and hoy["ruta_id"] == ZONA and hoy["ruta"] == "Cataviña" and hoy["base"] == 0.0
    assert [x["nombre"] for x in hoy["lugares"]][:4] == ["Tijuana", "Rosarito", "Ensenada", "San Vicente"]
    assert hoy["lugares"][0]["km"] == 0.0 and hoy["lugares"][-1]["km"] == hoy["total"] == e["piezas"][0]["km"]
    assert [x["tipo"] for x in hoy["lugares"]][:3] == ["salida", "paso", "sello"] and hoy["lugares"][-1]["tipo"] == "fin"
    assert len(hoy["lugares"]) <= 9   # eight places and the start: the drawings fit
    assert hoy["km"] == 0.0 and hoy["falta"]["lugar"] == "Rosarito"
    assert hoy["orden"] == {"pieza": 1, "piezas": 4, "meta": {"nombre": "Cataviña", "km": hoy["total"]}, "etapa": {"n": 1, "de": 9}}


def test_the_card_follows_the_person_across_stages_and_into_the_next_piece(web_ctx):
    uid, cl = persona(web_ctx)
    elegir(cl)
    with web_ctx.sesiones() as db:
        correr(db, uid, D0, sola(ORDEN[0]) + 5.0)   # stage 1 done, 5 km into stage 2
    api = cl.get("/api/viaje").json()["orden"]["viajes"][0]
    assert api["ruta_actual"] == "bc_san_quintin"
    assert api["hoy"]["km"] == pytest.approx(sola(ORDEN[0]) + 5.0, abs=0.1) and api["hoy"]["falta"]["lugar"] in ("San Vicente", "Colonet")
    with web_ctx.sesiones() as db:
        correr(db, uid, D0, sum(sola(s) for s in ORDEN[1:3]))   # through the goal and a bit more
    api = cl.get("/api/viaje").json()["orden"]["viajes"][0]
    assert api["llego_meta"] is True and api["pieza_actual"] == 1 and api["hoy"]["ruta"] == "Santa Rosalía"
    assert api["hoy"]["base"] == api["piezas"][0]["km"] and api["hoy"]["lugares"][0]["nombre"] == "Cataviña" and api["hoy"]["km"] < 10


def test_ui_viaje_of_hoy_is_that_card_with_the_switch_on_and_nothing_with_it_off(web_ctx):
    uid, cl = persona(web_ctx)
    elegir(cl)
    ui = cl.get("/data.json").json()["ui"]
    assert ui["viaje"]["estado"] == "en_camino" and ui["viaje"]["orden"]["pieza"] == 1 and ui["viaje"]["lugares"][0]["nombre"] == "Tijuana"
    with web_ctx.sesiones() as db:
        db.get(Usuario, uid).viajes_en_orden = False
        db.commit()
    assert cl.get("/data.json").json()["ui"].get("viaje") is None


def test_the_card_comes_from_para_hoy_with_the_photo_slot(web_ctx):
    uid, cl = persona(web_ctx)
    elegir(cl)
    with web_ctx.sesiones() as db:
        tarjeta = viaje_estado.para_hoy(db, db.get(Usuario, uid), D0, set(), False, "en")
    assert tarjeta["lugares"][0]["nombre"] == "Tijuana" and "foto" in tarjeta and viaje_etapas.es_orden(None) is False
