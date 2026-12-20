"""C1: several emails per account (correos_cuenta); one lookup, uniqueness across both places, code goes to the typed email."""
from ayudas import codigo_de, con_codigo, crear_usuario, post
from sqlalchemy import select

from web import apple, auth, cuenta, google
from web.modelos import CorreoCuenta, Usuario, ahora


def _con_extra(ctx, principal="a@x.com", extra="b@x.com"):
    uid = crear_usuario(ctx, principal)
    with ctx.sesiones() as db:
        assert auth.agregar_correo(db, db.get(Usuario, uid), extra)
    return uid


def test_email_code_with_extra_email_reaches_same_account(web_ctx):
    uid = _con_extra(web_ctx)
    cl = web_ctx.cliente()
    post(cl, "/entrar", correo=" B@X.com ")
    para, _, texto = web_ctx.enviados[-1]
    assert para == "b@x.com"   # the code goes to the typed email, not the main one
    r = con_codigo(cl, "b@x.com", codigo_de(web_ctx))
    assert r.status_code == 303
    with web_ctx.sesiones() as db:
        assert db.scalar(select(Usuario).where(Usuario.id == uid)) is not None
        assert db.query(Usuario).count() == 1   # no second account was created


def test_lookup_main_and_extra_normalized(web_ctx):
    uid = _con_extra(web_ctx)
    with web_ctx.sesiones() as db:
        assert auth.buscar_por_correo(db, "A@x.com").id == uid
        assert auth.buscar_por_correo(db, " B@X.com").id == uid
        assert auth.buscar_por_correo(db, "c@x.com") is None


def test_google_and_apple_match_by_extra_email(web_ctx):
    uid = _con_extra(web_ctx)
    with web_ctx.sesiones() as db:
        u, err = google.usuario_de_google(db, "g-sub", "b@x.com", None)
        assert u.id == uid and err == "" and u.google_sub == "g-sub"
    with web_ctx.sesiones() as db:
        u = apple.user_from_apple(db, {"sub": "ap-sub", "email": "b@x.com", "email_verified": True})
        assert u.id == uid and u.apple_sub == "ap-sub"
        assert db.query(Usuario).count() == 1


def test_uniqueness_both_directions(web_ctx):
    uid = _con_extra(web_ctx)
    otro = crear_usuario(web_ctx, "c@x.com")
    with web_ctx.sesiones() as db:
        assert not auth.correo_libre(db, "a@x.com") and not auth.correo_libre(db, "B@x.com") and auth.correo_libre(db, "z@x.com")
        assert not auth.agregar_correo(db, db.get(Usuario, otro), "a@x.com")   # main of another account
        assert not auth.agregar_correo(db, db.get(Usuario, otro), "b@x.com")   # extra of another account
        assert not auth.agregar_correo(db, db.get(Usuario, uid), "b@x.com")    # already its own
        assert not auth.agregar_correo(db, db.get(Usuario, uid), "no-es-correo")
        assert auth.crear_o_buscar(db, "b@x.com").id == uid                      # an extra email never makes a new account
        assert auth.aceptar_invitacion(db, auth.crear_invitacion(db, None), "b@x.com") is None


def test_cap_of_five_extra_emails(web_ctx):
    uid = crear_usuario(web_ctx, "a@x.com")
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        for i in range(auth.MAX_CORREOS_EXTRA):
            assert auth.agregar_correo(db, u, f"e{i}@x.com")
        assert not auth.agregar_correo(db, u, "e9@x.com")


def test_deletion_frees_extra_emails_and_download_lists_them(web_ctx):
    uid = _con_extra(web_ctx)
    with web_ctx.sesiones() as db:
        assert cuenta.datos_de(db, db.get(Usuario, uid))["cuenta.json"]["correos_extra"] == ["b@x.com"]
        cuenta.borrar_cuenta(db, db.get(Usuario, uid))
        assert db.query(CorreoCuenta).count() == 0
        assert auth.correo_libre(db, "b@x.com") and auth.correo_libre(db, "a@x.com")
        assert auth.crear_o_buscar(db, "b@x.com").correo == "b@x.com"   # the address can sign up again


def test_lookup_ignores_deleted_accounts(web_ctx):
    uid = _con_extra(web_ctx)
    with web_ctx.sesiones() as db:
        db.get(Usuario, uid).borrado = ahora()
        db.commit()
        assert auth.buscar_por_correo(db, "a@x.com") is None
        assert auth.buscar_por_correo(db, "b@x.com") is None
        assert not auth.correo_libre(db, "b@x.com")   # still unique in the table
