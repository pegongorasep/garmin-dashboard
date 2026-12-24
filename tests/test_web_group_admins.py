"""Group admins: the creator is always admin; any admin manages members and routes; nobody touches the creator."""
from web.modelos import MiembroGrupo, Usuario
from ayudas import crear, liga, post_grupos as post, sesion_grupos as sesion


def _setup(web_ctx):
    a, b, c = (sesion(web_ctx, f"{x}@x.com") for x in "abc")
    gid = crear(a)
    tk = liga(a, gid)
    post(b, f"/grupos/unirse/{tk}"), post(c, f"/grupos/unirse/{tk}")
    with web_ctx.sesiones() as db:
        ids = {x: db.query(Usuario).filter_by(correo=f"{x}@x.com").one().id for x in "abc"}
    return a, b, c, gid, ids


def _rol(web_ctx, gid, uid):
    with web_ctx.sesiones() as db:
        return db.query(MiembroGrupo).filter_by(grupo_id=gid, usuario_id=uid).one().rol


def test_promote_and_demote(web_ctx):
    a, b, c, gid, ids = _setup(web_ctx)
    assert post(b, f"/grupos/{gid}/admin/{ids['c']}", admin="1").status_code == 403   # a plain member can't
    assert post(a, f"/grupos/{gid}/admin/{ids['b']}", admin="1").status_code == 303
    assert _rol(web_ctx, gid, ids["b"]) == "admin"
    assert post(a, f"/grupos/{gid}/admin/99999", admin="1").status_code == 404
    # the new admin can promote and demote others, rename and remove members
    assert post(b, f"/grupos/{gid}/admin/{ids['c']}", admin="1").status_code == 303
    assert post(b, f"/grupos/{gid}/admin/{ids['c']}", admin="0").status_code == 303
    assert _rol(web_ctx, gid, ids["c"]) == "miembro"
    assert post(b, f"/grupos/{gid}/nombre", nombre="Nuevo").status_code == 303
    assert post(b, f"/grupos/{gid}/invitar").status_code == 200
    assert post(b, f"/grupos/{gid}/quitar/{ids['c']}").status_code == 303
    assert c.get(f"/grupos/{gid}").status_code == 404


def test_creator_is_untouchable(web_ctx):
    a, b, c, gid, ids = _setup(web_ctx)
    post(a, f"/grupos/{gid}/admin/{ids['b']}", admin="1")
    assert post(b, f"/grupos/{gid}/admin/{ids['a']}", admin="0").status_code == 403
    assert post(b, f"/grupos/{gid}/quitar/{ids['a']}").status_code == 403
    assert post(a, f"/grupos/{gid}/admin/{ids['a']}", admin="0").status_code == 403
    assert _rol(web_ctx, gid, ids["a"]) == "admin"
    assert a.get(f"/grupos/{gid}").status_code == 200 and b.get(f"/grupos/{gid}").status_code == 200


def test_page_shows_actions_only_to_admins(web_ctx):
    a, b, c, gid, ids = _setup(web_ctx)
    html = a.get(f"/grupos/{gid}").text
    assert f"/grupos/{gid}/admin/{ids['b']}" in html and "Hacer administrador" in html and "Creador" in html
    assert f"/grupos/{gid}/admin/{ids['a']}" not in html
    assert "/admin/" not in c.get(f"/grupos/{gid}").text
    post(a, f"/grupos/{gid}/admin/{ids['b']}", admin="1")
    assert "Quitar administrador" in a.get(f"/grupos/{gid}").text


def test_group_route_requires_admin(web_ctx):
    a, b, c, gid, ids = _setup(web_ctx)
    ruta = {"pais": "mx", "ruta": "x"}
    assert post(a, f"/api/grupos/{gid}/viaje/elegir", pais="yucatan", ruta="progreso").status_code == 200   # a route is running: admin only
    assert post(b, f"/api/grupos/{gid}/viaje/elegir", **ruta).status_code == 403
    post(a, f"/grupos/{gid}/admin/{ids['b']}", admin="1")
    assert post(b, f"/api/grupos/{gid}/viaje/elegir", **ruta).status_code != 403   # admin passes the check (route itself may be 400)
    assert b.get(f"/api/grupos/{gid}").json()["admin"] is True
    assert c.get(f"/api/grupos/{gid}").json()["admin"] is False
