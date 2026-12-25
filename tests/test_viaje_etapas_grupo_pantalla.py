"""B3: what the screens of an ordered trip need in the JSON of a group: the Hoy card of its piece (with the faces), whether changing stage moves
the km, and the line for who enters mid-stage. The rules are in `test_viaje_etapas_grupo.py`."""
from datetime import date, datetime

import pytest
import sqlalchemy as sa

from web import viaje_grupo, viajes_en_orden
from web.modelos import ViajeTramo
from test_viaje_etapas_grupo import ZONA, api, empezar
from test_web_viaje_grupo import Mundo


@pytest.fixture
def m(web_ctx):
    mundo = Mundo(web_ctx)
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "grupo", mundo.gid, True)
    return mundo


def test_the_hoy_card_of_a_group_is_its_piece_with_the_faces(m):
    empezar(m)
    with m.ctx.sesiones() as db:
        tarjetas = viaje_grupo.para_hoy(db, db.get(viaje_grupo.Usuario, m.ids["Ana"]), date(2026, 11, 20), "es")
    assert len(tarjetas) == 1
    t = tarjetas[0]
    assert t["estado"] == "en_camino" and t["grupo"] == "Los Fieras" and t["ruta"] == "Cataviña" and t["ruta_id"] == ZONA
    assert t["lugares"][0]["nombre"] == "Tijuana" and t["lugares"][-1]["tipo"] == "fin" and t["total"] == t["lugares"][-1]["km"] == 481.0
    assert t["orden"]["pieza"] == 1 and t["orden"]["etapa"] == {"n": 1, "de": 9} and len(t["corredores"]) == 3


def test_the_group_card_passes_the_privacy_list(m):
    empezar(m)
    datos = m.cl["Ana"].get("/data.json").json()   # without `ui` the white list refused it
    assert datos["ui"]["viajes_grupo"][0]["orden"]["meta"]["nombre"] == "Cataviña"


def test_changing_stage_says_if_the_km_move(m):
    empezar(m)
    assert api(m)["orden"]["viajes"][0]["mueve"] is False   # chosen by hand: its km stay saved in it
    m.corre("Ana", 21, 115)
    m.dia(21)
    e = api(m)["orden"]["viajes"][0]
    assert e["ruta_actual"] == "bc_san_quintin" and e["mueve"] is True   # the system just started it: the km would move
    m.dia(30)   # the first days of the stage pass
    assert api(m)["orden"]["viajes"][0]["mueve"] is False


def test_a_member_who_enters_mid_stage_sees_where_the_group_is(m, web_ctx):
    empezar(m)
    m.dia(21)
    with web_ctx.sesiones() as db:
        m.nuevo(db, "Dani", unir=True)
        db.commit()
        viaje_grupo.entra(db, m.gid, m.ids["Dani"], date(2026, 11, 21), nuevo=True)
        db.commit()
        for t in db.scalars(sa.select(ViajeTramo).where(ViajeTramo.usuario_id != m.ids["Dani"])):
            t.creado = datetime(2026, 11, 20, 9, 0)   # the stage began earlier than the arrival of Dani
        db.commit()
    assert "entraste" not in api(m, "Ana")["orden"]["viajes"][0]
    assert api(m, "Dani")["orden"]["viajes"][0]["entraste"] == {"etapa": 1, "de": 9, "destino": "Ensenada"}
