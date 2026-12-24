"""What a stamp says besides its drawing: ink by level, running or walking, the zone emblem and the faces of a group stamp."""
from datetime import date

import pytest

from web import sello_marca
from web.modelos import Grupo, MiembroGrupo, Sello
from ayudas import crear_usuario


@pytest.mark.parametrize("nivel,tinta", [(1, "jade"), (2, "jade"), (3, "maya"), (4, "maya"), (5, "rosa"), (6, "rosa"), (7, "plata"), (None, "camino")])
def test_tinta_by_level(nivel, tinta):
    assert sello_marca.tinta_de(nivel) == tinta


def test_gold_and_camino_have_their_own_ink_and_no_level():
    import viaje
    assert sello_marca.tinta_de(7, oro=True) == "oro"
    for pais, emblema in (("yucatan", "peninsula"), ("holanda", "molino"), ("camino_primitivo", "concha")):
        m = sello_marca.marca_de(viaje.cargar(pais), None, oro=True)
        assert m == {"nivel": None, "tinta": "oro", "modo": "correr", "emblema": emblema}   # each zone's gold stamp draws something of its own
    camino = sello_marca.marca_de(viaje.cargar("camino_primitivo"), "santiago")
    assert camino["nivel"] is None and camino["tinta"] == "camino"


def test_walking_version_takes_the_level_of_its_route():
    import viaje
    y = viaje.cargar("yucatan")
    assert sello_marca.marca_de(y, "campeche") == {"nivel": 4, "tinta": "maya", "modo": "correr"}
    assert sello_marca.marca_de(y, "vuelta__caminata") == {"nivel": 7, "tinta": "plata", "modo": "caminar"}


def test_recortar_caps_at_three_and_counts_the_rest():
    assert sello_marca.recortar([1, 2]) == ([1, 2], 0)
    assert sello_marca.recortar([1, 2, 3, 4, 5]) == ([1, 2, 3], 2)
    assert sello_marca.recortar([]) == ([], 0)


def test_caras_de_grupo_viewer_first_no_paused_no_blocked_cap_three(web_ctx):
    ids = [crear_usuario(web_ctx, f"c{i}@x.com") for i in range(6)]
    with web_ctx.sesiones() as db:
        g = Grupo(nombre="Las del parque", creado_por=ids[0]) if "creado_por" in Grupo.__table__.c else Grupo(nombre="Las del parque")
        db.add(g)
        db.flush()
        for i in ids:
            db.add(MiembroGrupo(grupo_id=g.id, usuario_id=i, pausado=(i == ids[2])))
        db.commit()
        gid = g.id
    with web_ctx.sesiones() as db:
        r = sello_marca.caras_de_grupo(db, ids[1], gid, {ids[3]})   # ids[2] paused, ids[3] blocked
        assert [c["color"] for c in r["caras"]] == [0, 1, 2] and r["mas"] == 1   # 5 visible: viewer, 0, 1... capped at 3
        assert all(set(c) == {"iniciales", "color", "foto"} for c in r["caras"])
        assert sello_marca.caras_de_grupo(db, ids[1], 99999, set()) == {"caras": [], "mas": 0}
