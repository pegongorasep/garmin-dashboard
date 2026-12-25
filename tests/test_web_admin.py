"""F7b: panel de admin."""
from datetime import timedelta


from web.modelos import Invitacion, Subida, Usuario, ahora
from ayudas import codigo_de, csrf_de, listo


def admin_listo(ctx):
    a, cl = listo(ctx, "pedro@example.com")   # ADMIN_CORREO de la prueba
    return a, cl


def test_no_admin_recibe_404(web_ctx):
    _, cl = listo(web_ctx, "a@x.com")
    assert cl.get("/admin").status_code == 404
    assert web_ctx.cliente().get("/admin").status_code == 404
    assert cl.get("/privacidad/mis-datos").status_code == 200
    assert "menu_admin" not in cl.get("/data.json").json()["ui"]
    csrf = csrf_de(cl.get("/privacidad/mis-datos").text)
    assert cl.post("/admin/invitar", data={"csrf": csrf, "nota": "x"}).status_code == 404
    with web_ctx.sesiones() as db:
        assert db.query(Invitacion).count() == 0


def test_admin_crea_y_revoca_invitacion(web_ctx):
    _, cl = admin_listo(web_ctx)
    assert {"/admin", "/admin/uso"} <= {i["url"] for i in cl.get("/data.json").json()["ui"]["menu_admin"]["items"]}
    html = cl.get("/admin").text
    r = cl.post("/admin/invitar", data={"csrf": csrf_de(html), "nota": "para Luis"})
    assert r.status_code == 200 and "https://ahilallevas.test/invitacion/" in r.text
    r2 = cl.get("/admin")
    assert "para Luis" in r2.text and "Revocar" in r2.text
    with web_ctx.sesiones() as db:
        inv = db.query(Invitacion).one()
        h = inv.token_hash
    r3 = cl.post("/admin/revocar", data={"csrf": csrf_de(r2.text), "id": h})
    assert "Invitación revocada" in r3.text
    with web_ctx.sesiones() as db:
        assert db.query(Invitacion).count() == 0
    assert "https://ahilallevas.test/invitacion/" not in cl.get("/admin").text   # el token no queda a la vista


def test_lista_solo_columnas_y_atrasados(web_ctx):
    _, cl = admin_listo(web_ctx)
    b, _ = listo(web_ctx, "b@x.com")
    c, _ = listo(web_ctx, "c@x.com")
    with web_ctx.sesiones() as db:
        db.add(Subida(usuario_id=b, motor="abc123", fecha=ahora() - timedelta(days=5)))
        db.add(Subida(usuario_id=c, motor="abc123", fecha=ahora()))
        ub = db.get(Usuario, b)
        ub.apodo, ub.repo = "Beto", "beto/garmin"
        db.commit()
    t = cl.get("/admin").text
    assert "b@x.com" in t and "Beto" in t and "beto/garmin" in t and "abc123" in t
    assert t.count("<strong>atrasado</strong>") == 1
    assert "/a/" not in t   # no es coach de nadie: ninguna liga a dashboards ajenos
    for secreto in ("restingValue", "calendarDate", "z2_min"):
        assert secreto not in t


def test_permiso_de_ver_el_sistema_de_diseno(web_ctx):
    admin_id, cl = admin_listo(web_ctx)
    b, cl_b = listo(web_ctx, "b@x.com")
    assert cl_b.get("/diseno").status_code == 404
    html = cl.get("/admin").text
    assert "Nadie más tiene permiso" in html and f'<option value="{admin_id}"' not in html.split("Viajes en orden (prueba)")[0]   # the next card lists the admin too
    r = cl.post("/admin/diseno", data={"csrf": csrf_de(html), "id": str(b), "acceso": "1"})
    assert r.status_code == 200 and "b@x.com ya puede ver" in r.text
    assert cl_b.get("/diseno").status_code == 200
    ui = cl_b.get("/data.json").json()["ui"]
    assert [i["url"] for i in ui["menu"]] == ["/ajustes/inicio", "/notificaciones", "/#monito", "/actividad/nueva", "/aprende", "/instalar?ver=1", "/diseno", "/salir"] and "menu_admin" not in ui
    assert cl_b.get("/admin").status_code == 404   # solo el catálogo, nada más del admin
    r = cl.post("/admin/diseno", data={"csrf": csrf_de(r.text), "id": str(b), "acceso": "0"})
    assert "b@x.com ya no puede ver" in r.text
    assert cl_b.get("/diseno").status_code == 404
    assert "/diseno" not in [i["url"] for i in cl_b.get("/data.json").json()["ui"]["menu"]]


def test_el_permiso_solo_lo_da_el_admin_y_a_cuentas_que_existen(web_ctx):
    admin_id, cl = admin_listo(web_ctx)
    b, cl_b = listo(web_ctx, "b@x.com")
    csrf_b = csrf_de(cl_b.get("/privacidad/mis-datos").text)
    assert cl_b.post("/admin/diseno", data={"csrf": csrf_b, "id": str(b), "acceso": "1"}).status_code == 404
    assert cl.post("/admin/diseno", data={"id": str(b), "acceso": "1"}).status_code == 403   # sin CSRF
    csrf = csrf_de(cl.get("/admin").text)
    for datos in ({"id": "9999", "acceso": "1"}, {"id": "x", "acceso": "1"}, {"id": str(admin_id), "acceso": "0"},
                  {"id": str(b), "acceso": "otro"}):
        assert cl.post("/admin/diseno", data={"csrf": csrf, **datos}).status_code == 404
    with web_ctx.sesiones() as db:
        assert db.get(Usuario, b).ve_diseno is None


def test_la_invitacion_usada_pasa_a_ya_usadas_con_su_correo(web_ctx):
    _, cl = admin_listo(web_ctx)
    r = cl.post("/admin/invitar", data={"csrf": csrf_de(cl.get("/admin").text), "nota": "para Luis"})
    assert "data-liga" in r.text and "data-copiar" in r.text and 'data-copiar-liga="invita-caja"' in r.text
    token = r.text.split("/invitacion/")[1].split("<")[0]
    nuevo = web_ctx.cliente()
    assert nuevo.post(f"/invitacion/{token}", data={"csrf": csrf_de(nuevo.get(f"/invitacion/{token}").text),
                                                     "correo": "luis@x.com"}).status_code == 200
    url = nuevo.post("/entrar/codigo", data={"csrf": csrf_de(nuevo.get("/entrar").text), "correo": "luis@x.com", "codigo": codigo_de(web_ctx)}).headers["location"]
    assert nuevo.post(url + "/crear", data={"csrf": csrf_de(nuevo.get(url).text)}).status_code == 303   # «Sí, soy nuevo»
    t = cl.get("/admin").text
    assert "Revocar" not in t and "No hay invitaciones pendientes." in t
    assert "Ya usadas" in t and "para Luis · luis@x.com · entró el" in t
