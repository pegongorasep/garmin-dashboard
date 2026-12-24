"""A group trip starts with what each member has done this week (docs/PLAN_NIVELES_RUTAS.md, T1): Monday 00:00 local to now, only since they
joined the group, never what already counted in another trip of the group, never more than one week."""
from datetime import datetime

import sqlalchemy as sa

from web.modelos import MiembroGrupo
from test_web_viaje_grupo import Mundo, viajes_redondos  # noqa: F401  (the fixture rounds Progreso to 35 km, Izamal to 70)

# Nov 2026: Monday 16, Tuesday 17, Thursday 19, Monday 23, Wednesday 25. The clock sits at 18:00 UTC (noon in Mérida).


def unidos(m, cuando: datetime, quienes=None):
    with m.ctx.sesiones() as db:
        for nombre in quienes or m.ids:
            db.execute(sa.update(MiembroGrupo).where(MiembroGrupo.usuario_id == m.ids[nombre]).values(unido=cuando))
        db.commit()


def test_lo_caminado_el_martes_cuenta_si_se_elige_la_ruta_el_jueves(web_ctx, viajes_redondos):
    m = Mundo(web_ctx, nombres=("Ana",), dia_ini=19)
    unidos(m, datetime(2026, 11, 2, 12))
    m.corre("Ana", 17, 2.0, tipo="walking")
    m.corre("Ana", 13, 9.0)   # last week: never
    d = m.elegir("progreso").json()
    assert d["km"] == 2.0
    assert "2" in d["textos"]["arranca"] and "esta semana" in d["textos"]["arranca"]


def test_sin_nada_esta_semana_no_sale_el_renglon(web_ctx, viajes_redondos):
    m = Mundo(web_ctx, nombres=("Ana",), dia_ini=19)
    unidos(m, datetime(2026, 11, 2, 12))
    m.corre("Ana", 13, 9.0)
    d = m.elegir("progreso").json()
    assert d["km"] == 0 and "arranca" not in d["textos"]


def test_solo_cuenta_desde_que_entro_al_grupo(web_ctx, viajes_redondos):
    m = Mundo(web_ctx, nombres=("Ana", "Beto"), dia_ini=19)
    unidos(m, datetime(2026, 11, 2, 12), ["Ana"])
    unidos(m, datetime(2026, 11, 18, 14), ["Beto"])   # joined Wednesday (8:00 local)
    m.corre("Ana", 16, 3.0)
    m.corre("Beto", 17, 4.0)   # before joining: not for this group
    m.corre("Beto", 18, 5.0)
    assert m.elegir("progreso").json()["km"] == 8.0


def test_un_grupo_de_hace_meses_sin_viaje_solo_recibe_la_semana(web_ctx, viajes_redondos):
    m = Mundo(web_ctx, nombres=("Ana", "Beto"), dia_ini=19)
    unidos(m, datetime(2026, 8, 1, 12))
    for dia in (3, 5, 10):
        m.corre("Ana", dia, 6.0)
    m.corre("Beto", 17, 4.0)
    assert m.elegir("progreso").json()["km"] == 4.0


def test_si_cerraron_un_viaje_el_lunes_el_miercoles_no_arrastra_nada(web_ctx, viajes_redondos):
    m = Mundo(web_ctx, nombres=("Ana", "Beto"), dia_ini=16)
    unidos(m, datetime(2026, 11, 2, 12))
    m.elegir("progreso")   # 35 km for the two
    m.corre("Ana", 16, 20.0)
    m.corre("Beto", 16, 15.0)
    assert m.ver().json()["estado"] == "llego"
    m.dia(18)
    d = m.elegir("izamal").json()
    assert d["estado"] == "en_camino" and d["km"] == 0 and "arranca" not in d["textos"]


def test_lo_que_sobro_de_hace_semanas_no_entra_solo_lo_de_esta_semana(web_ctx, viajes_redondos):
    m = Mundo(web_ctx, nombres=("Ana",), dia_ini=2)
    unidos(m, datetime(2026, 11, 1, 12))
    m.elegir("progreso")   # 35 km alone
    m.corre("Ana", 2, 35.0)
    assert m.ver().json()["estado"] == "llego"
    m.corre("Ana", 4, 6.0)   # left over, two weeks old by the time the route is chosen
    m.corre("Ana", 17, 3.0)
    m.dia(19)
    assert m.elegir("izamal").json()["km"] == 3.0


def test_lo_de_esta_semana_nunca_completa_el_viaje_solo(web_ctx, viajes_redondos):
    m = Mundo(web_ctx, nombres=("Ana",), dia_ini=19)
    unidos(m, datetime(2026, 11, 2, 12))
    m.corre("Ana", 17, 40.0)   # more than the whole 35 km trip
    d = m.elegir("progreso").json()
    assert d["estado"] == "en_camino" and 0 < d["km"] < 35
