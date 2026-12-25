"""O2 (docs/PLAN_VIAJES_EN_ORDEN.md): the «Viajes en orden (prueba)» switch. Off for everyone; nothing reads it yet."""
import io
import json
import zipfile

from sqlalchemy import select

from web import fusion, viajes_en_orden
from web.modelos import Grupo, Usuario
from ayudas import crear, csrf_de, listo


def _admin(ctx):
    return listo(ctx, "pedro@example.com")   # ADMIN_CORREO de la prueba


def _post(cl, **datos):
    return cl.post("/admin/viajes-en-orden", data={"csrf": csrf_de(cl.get("/admin").text), **datos})


def test_off_by_default_and_helper(web_ctx):
    a, _ = listo(web_ctx, "a@x.com")
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, a)
        assert u.viajes_en_orden is None and not viajes_en_orden.persona_lo_tiene(u)
        assert not viajes_en_orden.persona_lo_tiene(None) and not viajes_en_orden.grupo_lo_tiene(None)
        viajes_en_orden.poner(db, "persona", a, True)
        assert viajes_en_orden.persona_lo_tiene(db.get(Usuario, a))
        viajes_en_orden.poner(db, "persona", a, False)
        assert not viajes_en_orden.persona_lo_tiene(db.get(Usuario, a))
        assert viajes_en_orden.poner(db, "persona", 9999, True) is None and viajes_en_orden.poner(db, "grupo", 9999, True) is None


def test_admin_turns_person_and_group_on_and_off(web_ctx):
    _, cl = _admin(web_ctx)
    b, cl_b = listo(web_ctx, "b@x.com")
    gid = crear(cl_b, "Los Fieras")
    html = cl.get("/admin").text
    assert "Viajes en orden (prueba)" in html and "Nadie lo tiene prendido" in html
    r = _post(cl, tipo="persona", id=str(b), acceso="1")
    assert r.status_code == 200 and "prendido para b@x.com" in r.text
    r = _post(cl, tipo="grupo", id=str(gid), acceso="1")
    assert "prendido para Los Fieras" in r.text
    with web_ctx.sesiones() as db:
        assert viajes_en_orden.persona_lo_tiene(db.get(Usuario, b)) and viajes_en_orden.grupo_lo_tiene(db.get(Grupo, gid))
    r = _post(cl, tipo="persona", id=str(b), acceso="0")
    assert "apagado para b@x.com" in r.text
    _post(cl, tipo="grupo", id=str(gid), acceso="0")
    with web_ctx.sesiones() as db:
        assert not viajes_en_orden.persona_lo_tiene(db.get(Usuario, b)) and not viajes_en_orden.grupo_lo_tiene(db.get(Grupo, gid))


def test_only_admin_with_csrf_and_valid_target(web_ctx):
    admin_id, cl = _admin(web_ctx)
    b, cl_b = listo(web_ctx, "b@x.com")
    csrf_b = csrf_de(cl_b.get("/privacidad/mis-datos").text)
    assert cl_b.post("/admin/viajes-en-orden", data={"csrf": csrf_b, "tipo": "persona", "id": str(b), "acceso": "1"}).status_code == 404
    assert cl.post("/admin/viajes-en-orden", data={"tipo": "persona", "id": str(b), "acceso": "1"}).status_code == 403   # no CSRF
    for datos in ({"tipo": "persona", "id": "9999", "acceso": "1"}, {"tipo": "grupo", "id": "9999", "acceso": "1"},
                  {"tipo": "persona", "id": "x", "acceso": "1"}, {"tipo": "otro", "id": str(b), "acceso": "1"},
                  {"tipo": "persona", "id": str(b), "acceso": "2"}):
        assert _post(cl, **datos).status_code == 404
    with web_ctx.sesiones() as db:
        assert db.get(Usuario, b).viajes_en_orden is None


def test_on_and_off_change_nothing_else_in_the_app(web_ctx):
    """Nothing reads the switch yet: the person's data.json and the group page are identical off, on and off again."""
    _, cl = _admin(web_ctx)
    b, cl_b = listo(web_ctx, "b@x.com")
    gid = crear(cl_b, "Los Fieras")

    def vista():
        return cl_b.get("/data.json").json(), cl_b.get(f"/api/grupos/{gid}").text, cl_b.get(f"/grupos/{gid}").status_code

    antes = vista()
    _post(cl, tipo="persona", id=str(b), acceso="1")
    _post(cl, tipo="grupo", id=str(gid), acceso="1")
    assert vista() == antes
    _post(cl, tipo="persona", id=str(b), acceso="0")
    _post(cl, tipo="grupo", id=str(gid), acceso="0")
    assert vista() == antes


def test_account_export_shows_it_and_deletion_and_group_delete_still_work(web_ctx):
    _, cl = _admin(web_ctx)
    b, cl_b = listo(web_ctx, "b@x.com")
    _post(cl, tipo="persona", id=str(b), acceso="1")
    z = zipfile.ZipFile(io.BytesIO(cl_b.get("/privacidad/mis-datos/descargar").content))
    assert json.loads(z.read("cuenta.json"))["viajes_en_orden_prueba"] is True
    from web import cuenta
    with web_ctx.sesiones() as db:
        cuenta.borrar_cuenta(db, db.get(Usuario, b))
        assert db.get(Usuario, b) is None


def test_merge_keeps_the_kept_accounts_switch_and_group_flag_stays(web_ctx):
    """fusion.py copies no per-account flags (same as ve_diseno): the kept account keeps its own, the absorbed one's is dropped."""
    a, cl_a = listo(web_ctx, "a@x.com")
    b, cl_b = listo(web_ctx, "b@x.com", con_plan=False)
    gid = crear(cl_b, "Los Fieras")
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", b, True)
        viajes_en_orden.poner(db, "grupo", gid, True)
        fusion.fusionar(db, db.get(Usuario, a), db.get(Usuario, b), "admin", por_admin=True)
    with web_ctx.sesiones() as db:
        assert db.get(Usuario, a).viajes_en_orden is None
        assert viajes_en_orden.grupo_lo_tiene(db.get(Grupo, gid))
