"""A group with no active route (never chosen, arrived or abandoned) can be started by any member; only the admin changes or abandons
an active route. Chat lines for joining, leaving and the admin role passing."""
import pytest

from test_web_viaje_grupo import Mundo, llegar, abandonar, viajes_redondos  # noqa: F401 - autouse fixture: round trips
from ayudas import liga, post_grupos as post, tres, uid_de
from web.modelos import Usuario


@pytest.fixture
def m(web_ctx):
    return Mundo(web_ctx)


def test_sin_viaje_cualquier_miembro_puede_empezar_y_ver_la_tarjeta(m, web_ctx):
    assert m.ver("Beto").json()["puede_elegir"] is True
    assert m.cl["Beto"].get(f"/api/grupos/{m.gid}").json()["viaje"] == {"estado": "sin_empezar", "ruta": None, "sentido": "ida"}
    assert m.elegir("progreso", "Beto").status_code == 200
    assert m.ver("Carla").json()["estado"] == "en_camino"


def test_con_ruta_activa_solo_el_admin_cambia_o_abandona(m):
    m.elegir("progreso", "Beto")
    assert m.ver("Beto").json()["puede_elegir"] is False and m.ver("Ana").json()["puede_elegir"] is True
    assert m.elegir("izamal", "Beto").status_code == 403
    assert m.elegir("izamal", "Ana").status_code == 200
    m.dia(21)
    assert m.post("Beto", f"/api/grupos/{m.gid}/viaje/abandonar", ruta="izamal").status_code == 403
    assert abandonar(m, "izamal").status_code == 200


def test_tras_llegar_o_abandonar_cualquier_miembro_elige_la_siguiente(m):
    llegar(m, exacto=True)
    assert m.ver("Carla").json()["puede_elegir"] is True
    m.dia(25)
    assert m.elegir("izamal", "Carla").status_code == 200
    abandonar(m, "izamal")
    assert m.ver("Beto").json()["puede_elegir"] is True
    assert m.elegir("progreso", "Beto").status_code == 200
    assert m.elegir("izamal", "Beto").status_code == 403   # active again: admin only


# --- chat lines ---

def lineas(cl, gid):
    r = cl.get(f"/api/grupos/{gid}/chat")
    assert r.status_code == 200
    return [x["texto"] for x in r.json()["mensajes"] if x["tipo"] == "auto"]


def nombrar(ctx, **nombres):
    with ctx.sesiones() as db:
        for correo, nombre in nombres.items():
            db.query(Usuario).filter_by(correo=f"{correo}@x.com").one().nombre = nombre
        db.commit()


def test_entrar_y_salir_dejan_una_linea_en_el_chat(web_ctx):
    a, b, c, gid = tres(web_ctx, con_lineas=True)
    nombrar(web_ctx, a="Daniela", b="Marifer", c="Luz")
    assert lineas(a, gid) == ["Marifer entró al grupo"]
    post(c, f"/grupos/unirse/{liga(a, gid)}")
    assert lineas(a, gid) == ["Marifer entró al grupo", "Luz entró al grupo"]
    post(b, f"/grupos/{gid}/salir")
    assert lineas(a, gid)[-1] == "Marifer salió del grupo"
    assert lineas(c, gid)[-1] == "Marifer salió del grupo"


def test_pasa_la_administracion_y_se_dice(web_ctx):
    a, b, c, gid = tres(web_ctx, con_lineas=True)
    nombrar(web_ctx, a="Daniela", b="Marifer")
    post(a, f"/grupos/{gid}/salir")   # the admin leaves: Marifer, the oldest, takes over
    assert lineas(b, gid)[-2:] == ["Daniela salió del grupo", "Marifer ahora administra el grupo"]
    post(c, f"/grupos/unirse/{liga(b, gid)}")
    nombrar(web_ctx, c="Luz")
    post(b, f"/grupos/{gid}/admin/{uid_de(web_ctx, 'c@x.com')}", admin="1")
    assert lineas(b, gid)[-1] == "Luz ahora administra el grupo"


def test_las_lineas_salen_en_ingles(web_ctx):
    a, b, c, gid = tres(web_ctx, con_lineas=True)
    nombrar(web_ctx, a="Daniela", b="Marifer")
    a.cookies.set("idioma", "en")
    assert lineas(a, gid) == ["Marifer joined the group"]
    post(b, f"/grupos/{gid}/salir")
    assert lineas(a, gid)[-1] == "Marifer left the group"
