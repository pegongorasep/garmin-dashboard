"""Sim6 B1: a member who put 0 km in a group trip does not celebrate what the trip gave (own km, per trip), through the real functions."""
from test_web_avisos_grupo import camina, m  # noqa: F401 - the fixture
from test_web_viaje_grupo import viajes_redondos  # noqa: F401 - autouse fixture: round trips
from datetime import datetime

import sqlalchemy as sa

from web import premios
from web.modelos import MiembroGrupo


def _unidos_desde_siempre(m):  # noqa: F811
    with m.ctx.sesiones() as db:
        db.execute(sa.update(MiembroGrupo).values(unido=datetime(2026, 11, 1)))
        db.commit()


def _celebra(m, quien):  # noqa: F811
    return m.cl[quien].get("/data.json").json()["ui"]["novedades"]


def test_member_who_never_walked_is_silenced_while_the_walkers_celebrate(m):  # noqa: F811
    _unidos_desde_siempre(m)
    assert m.elegir("progreso").status_code in (200, 303)   # 35 km
    camina(m, "Ana", 30)
    camina(m, "Beto", 12)   # arrives; Carla never walked
    with m.ctx.sesiones() as db:
        assert premios.viajes_sin_km(db, m.ids["Carla"]) == {(m.gid, "progreso")}
        assert premios.viajes_sin_km(db, m.ids["Ana"]) == set()
        assert premios.viajes_sin_km(db, m.ids["Beto"]) == set()
    assert _celebra(m, "Carla") == []
    assert _celebra(m, "Ana") and _celebra(m, "Ana")[0]["zona"] == "yucatan"


def test_zero_km_in_trip_one_is_not_forgiven_by_walking_in_trip_two(m):  # noqa: F811
    _unidos_desde_siempre(m)
    assert m.elegir("progreso").status_code in (200, 303)
    camina(m, "Ana", 30)
    camina(m, "Beto", 12)   # arrives: trip 1 done
    assert m.elegir("izamal").status_code in (200, 303)
    camina(m, "Carla", 5)   # Carla walks only in trip 2
    with m.ctx.sesiones() as db:
        sin = premios.viajes_sin_km(db, m.ids["Carla"])
        assert (m.gid, "progreso") in sin and (m.gid, "izamal") not in sin
