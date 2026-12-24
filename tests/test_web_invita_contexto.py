"""Sign-up through a group invitation keeps saying who invites and to which group; the name step proposes a handle."""
from tests.ayudas import crear, csrf_de, liga, sesion_grupos
from tests.test_web_cuenta_nueva import con_correo, responder
from web import usuario_nombre
from web.modelos import Usuario


def test_landing_names_inviter_and_group_through_the_steps(web_ctx):
    a = sesion_grupos(web_ctx, "dueno@x.com")
    token = liga(a, crear(a, "Los Ancona"))
    cl = web_ctx.cliente()
    assert cl.get(f"/grupos/unirse/{token}").status_code == 303
    page = cl.get("/entrar").text
    assert "te invita a caminar en «Los Ancona»" in page and "Ana te invita" in page
    assert "Prueba" not in page.split("te invita")[0][-40:]   # first name only, never the surname
    url = con_correo(web_ctx, cl, "invitado@x.com")
    assert "te invita a caminar en «Los Ancona»" in cl.get(url).text
    responder(cl, url, "crear")
    assert "te invita a caminar en «Los Ancona»" in cl.get("/perfil").text


def test_no_invitation_no_line(web_ctx):
    assert "te invita" not in web_ctx.cliente().get("/entrar").text


def test_handle_suggestion_follows_the_name(web_ctx):
    a = sesion_grupos(web_ctx, "dueno@x.com")
    from tests.ayudas import crear_usuario
    crear_usuario(web_ctx, "otro@x.com")
    with web_ctx.sesiones() as db:
        db.query(Usuario).filter_by(correo="otro@x.com").update({"usuario": "ramon.ancona"})
        db.commit()
    g = lambda n, ap: a.get("/api/usuario/sugerir", params={"n": n, "a": ap}).json()["usuario"]   # noqa: E731
    assert g("Ramón", "Ancona") == "ramon.ancona2"   # taken by someone else: a number is appended
    assert g("Luz", "Rey") == "luz.rey"
    assert g("", "") == ""
    assert usuario_nombre.valido(g("Ramón", "Ancona"))


def test_privacy_leads_with_two_plain_sentences_and_keeps_the_consent(web_ctx):
    cl = web_ctx.cliente()
    url = con_correo(web_ctx, cl, "nuevo@x.com")
    responder(cl, url, "crear")
    page = cl.get("/perfil").text
    assert page.index("No lo vendemos ni lo compartimos") < page.index("Leer el detalle") < page.index("datos personales sensibles")
    assert 'name="acepto"' in page and "acepto expresamente" in page
