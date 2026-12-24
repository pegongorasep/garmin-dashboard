"""Simulation round 3: chat lines made from an activity follow it when it is corrected or deleted."""
import pytest
import sqlalchemy as sa

from ayudas import datos, enviar
from test_web_avisos_grupo import camina
from test_web_chat_auto import filas, textos
from test_web_viaje_grupo import Mundo, viajes_redondos  # noqa: F401 - autouse fixture: round trips
from web.modelos import ActividadManual


@pytest.fixture
def m(web_ctx):
    return Mundo(web_ctx)


def actividad_de(m, quien):
    with m.ctx.sesiones() as db:
        return db.scalars(sa.select(ActividadManual.id).where(ActividadManual.usuario_id == m.ids[quien]).order_by(ActividadManual.id)).all()[-1]


def corregir(m, quien, aid, km):
    r = enviar(m.cl[quien], f"/actividad/{aid}", datos(tipo="caminar", fecha="2026-11-20", distancia=str(km), tiempo="1:00:00"))
    assert r.status_code == 303


def test_editing_the_activity_rewrites_its_chat_line(m):
    camina(m, "Ana", 52)
    assert textos(m) == ["Ana caminó 52.0 km"]
    corregir(m, "Ana", actividad_de(m, "Ana"), 5.2)
    assert textos(m) == ["Ana caminó 5.2 km"]
    assert len(filas(m)) == 1


def test_deleting_the_activity_removes_its_chat_line(m):
    camina(m, "Ana", 3.2)
    camina(m, "Beto", 2)
    aid = actividad_de(m, "Ana")
    r = enviar(m.cl["Ana"], f"/actividad/{aid}/borrar", {}, ir=f"/actividad/{aid}")
    assert r.status_code == 303
    assert textos(m) == ["Beto caminó 2.0 km"]


def test_a_stop_line_goes_when_the_correction_leaves_the_group_before_it(m):
    assert m.elegir("cancun").status_code in (200, 303)
    camina(m, "Ana", 90)   # Chichén is at 93 of 240
    camina(m, "Beto", 5)
    assert [x for x in textos(m) if "Pasaron" in x]
    corregir(m, "Beto", actividad_de(m, "Beto"), 2.5)
    assert [x for x in textos(m) if "Pasaron" in x] == []
