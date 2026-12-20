"""C2: «Formas de entrar»: add an email by code (never reveals whether it has an account), main/extra/unlink rules."""
import re
from datetime import timedelta

from ayudas import crear_usuario, csrf_de, listo
from sqlalchemy import select

from web import auth, formas_entrar
from web.modelos import CorreoCuenta, PruebaCorreo, Usuario, ahora


def _codigo(ctx) -> str:
    return re.search(r"Tu código: (\d{6})", ctx.enviados[-1][2]).group(1)


def _pedir(cl, correo):
    return cl.post("/cuenta/formas/agregar", data={"csrf": csrf_de(cl.get("/cuenta/formas").text), "correo": correo})


def _poner(cl, codigo, correo):
    return cl.post("/cuenta/formas/codigo", data={"csrf": csrf_de(cl.get("/cuenta/formas").text), "correo": correo, "codigo": codigo})


def _post(cl, url, **campos):
    return cl.post(url, data={"csrf": csrf_de(cl.get("/cuenta/formas").text), **campos})


def _extras(ctx, uid):
    with ctx.sesiones() as db:
        return [c.correo for c in db.scalars(select(CorreoCuenta).where(CorreoCuenta.usuario_id == uid).order_by(CorreoCuenta.id))]


def test_page_lists_methods_and_needs_session(web_ctx):
    assert web_ctx.cliente().get("/cuenta/formas").headers["location"] == "/entrar"
    uid, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:
        auth.agregar_correo(db, db.get(Usuario, uid), "extra@x.com")
        correo = db.get(Usuario, uid).correo
    t = cl.get("/cuenta/formas").text
    assert correo in t and "extra@x.com" in t and "Apple" in t
    assert 'href="/cuenta/formas"' in cl.get("/privacidad/mis-datos").text
    for url in ("/cuenta/formas/agregar", "/cuenta/formas/codigo", "/cuenta/formas/quitar", "/cuenta/formas/principal",
                "/cuenta/formas/google/quitar", "/cuenta/formas/apple/quitar"):
        assert web_ctx.cliente().post(url, data={}).status_code == 403   # CSRF first


def test_add_free_email_end_to_end(web_ctx):
    uid, cl = listo(web_ctx)
    r = _pedir(cl, " Nuevo@X.com ")
    assert r.status_code == 200 and "nuevo@x.com" in r.text
    para, _, texto = web_ctx.enviados[-1]
    assert para == "nuevo@x.com" and "Alguien quiere agregar este correo" in texto
    r = _poner(cl, _codigo(web_ctx), "nuevo@x.com")
    assert r.headers["location"] == "/cuenta/formas?m=agregado"
    assert _extras(web_ctx, uid) == ["nuevo@x.com"]
    assert "Agregado" in cl.get(r.headers["location"]).text


def test_same_answer_for_free_and_taken_email(web_ctx):
    uid, cl = listo(web_ctx)
    crear_usuario(web_ctx, "otra@x.com")
    a = _pedir(cl, "libre@x.com")
    b = _pedir(cl, "otra@x.com")
    norm = lambda t, c: re.sub(r'name="csrf" value="[^"]+"', "", t).replace(c, "X")   # noqa: E731
    assert a.status_code == b.status_code == 200
    assert norm(a.text, "libre@x.com") == norm(b.text, "otra@x.com")
    assert web_ctx.enviados[-1][0] == "otra@x.com"   # the code goes to that email's owner


def test_taken_email_goes_to_merge_placeholder_and_changes_nothing(web_ctx):
    uid, cl = listo(web_ctx)
    otra = crear_usuario(web_ctx, "otra@x.com")
    _pedir(cl, "otra@x.com")
    r = _poner(cl, _codigo(web_ctx), "otra@x.com")
    loc = r.headers["location"]
    assert loc.startswith("/cuenta/unir/")
    assert "Pronto podrás unirlas" in cl.get(loc).text
    assert _extras(web_ctx, uid) == [] and _extras(web_ctx, otra) == []
    with web_ctx.sesiones() as db:
        p = db.scalar(select(PruebaCorreo))
        assert p.verificado_en is not None and p.usada_en is None
        assert db.query(Usuario).count() == 2
    # another account cannot use that proof
    _, otro_cl = listo(web_ctx, "intruso@x.com")
    assert otro_cl.get(loc).headers["location"].startswith("/cuenta/formas")


def test_own_email_is_already_yours(web_ctx):
    uid, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:
        auth.agregar_correo(db, db.get(Usuario, uid), "mio@x.com")
    _pedir(cl, "mio@x.com")
    r = _poner(cl, _codigo(web_ctx), "mio@x.com")
    assert r.headers["location"] == "/cuenta/formas?m=ya_tuyo"
    assert _extras(web_ctx, uid) == ["mio@x.com"]


def test_cap_reached(web_ctx):
    uid, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:
        for i in range(auth.MAX_CORREOS_EXTRA):
            assert auth.agregar_correo(db, db.get(Usuario, uid), f"e{i}@x.com")
    assert "Ya tienes el máximo" in cl.get("/cuenta/formas").text
    _pedir(cl, "mas@x.com")   # direct POST still allowed to send, but adding is refused
    r = _poner(cl, _codigo(web_ctx), "mas@x.com")
    assert r.headers["location"] == "/cuenta/formas?m=tope" and len(_extras(web_ctx, uid)) == auth.MAX_CORREOS_EXTRA


def test_code_bound_to_requester(web_ctx):
    uid, cl = listo(web_ctx)
    _pedir(cl, "nuevo@x.com")
    codigo = _codigo(web_ctx)
    otro = crear_usuario(web_ctx, "b@x.com")
    cl2 = web_ctx.cliente()
    from ayudas import entrar
    entrar(web_ctx, cl2, "b@x.com")
    r = _poner(cl2, codigo, "nuevo@x.com")
    assert r.status_code == 400 and _extras(web_ctx, otro) == []
    assert _poner(cl, codigo, "nuevo@x.com").headers["location"].endswith("agregado")   # the requester still can


def test_wrong_code_five_attempts_kills_proof(web_ctx):
    uid, cl = listo(web_ctx)
    _pedir(cl, "nuevo@x.com")
    bueno = _codigo(web_ctx)
    mal = "000000" if bueno != "000000" else "111111"
    for _ in range(formas_entrar.INTENTOS_PRUEBA):
        assert _poner(cl, mal, "nuevo@x.com").status_code == 400
    assert _poner(cl, bueno, "nuevo@x.com").status_code == 400   # dead even with the right code
    assert _extras(web_ctx, uid) == []


def test_expired_code(web_ctx):
    uid, cl = listo(web_ctx)
    _pedir(cl, "nuevo@x.com")
    with web_ctx.sesiones() as db:
        p = db.scalar(select(PruebaCorreo))
        p.expira = ahora() - timedelta(seconds=1)
        db.commit()
    assert _poner(cl, _codigo(web_ctx), "nuevo@x.com").status_code == 400
    assert _extras(web_ctx, uid) == []


def test_rate_limit_same_answer_no_mail(web_ctx):
    uid, cl = listo(web_ctx)
    for i in range(formas_entrar.ENVIOS_POR_HORA):
        _pedir(cl, f"n{i}@x.com")
    n = len(web_ctx.enviados)
    r = _pedir(cl, "otro@x.com")
    assert r.status_code == 200 and "otro@x.com" in r.text and len(web_ctx.enviados) == n   # same page, no mail


def test_rate_limit_per_target_email(web_ctx):
    for i in range(formas_entrar.ENVIOS_POR_HORA):
        crear_usuario(web_ctx, f"u{i}@x.com")
    with web_ctx.sesiones() as db:
        for u in db.scalars(select(Usuario)).all():
            db.add(PruebaCorreo(usuario_id=u.id, correo="victima@x.com", codigo_hash="x", expira=ahora()))
        db.commit()
    uid, cl = listo(web_ctx, "z@x.com")
    n = len(web_ctx.enviados)
    assert _pedir(cl, "victima@x.com").status_code == 200 and len(web_ctx.enviados) == n


def test_remove_and_make_main(web_ctx):
    uid, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        principal = u.correo
        auth.agregar_correo(db, u, "b@x.com")
        auth.agregar_correo(db, u, "c@x.com")
        ids = {c.correo: c.id for c in db.scalars(select(CorreoCuenta))}
    assert _post(cl, "/cuenta/formas/principal", id=ids["b@x.com"]).headers["location"].endswith("principal")
    with web_ctx.sesiones() as db:
        assert db.get(Usuario, uid).correo == "b@x.com"
        assert auth.buscar_por_correo(db, principal).id == uid   # old main is now an extra, still signs in
    assert sorted(_extras(web_ctx, uid)) == sorted([principal, "c@x.com"])
    assert _post(cl, "/cuenta/formas/quitar", id=ids["c@x.com"]).headers["location"].endswith("quitado")
    assert _extras(web_ctx, uid) == [principal]
    # someone else's extra email id: refused
    otra = crear_usuario(web_ctx, "otra@x.com")
    with web_ctx.sesiones() as db:
        auth.agregar_correo(db, db.get(Usuario, otra), "ajeno@x.com")
        aj = db.scalar(select(CorreoCuenta).where(CorreoCuenta.correo == "ajeno@x.com")).id
    assert _post(cl, "/cuenta/formas/quitar", id=aj).headers["location"].endswith("no_se_pudo")
    assert _extras(web_ctx, otra) == ["ajeno@x.com"]


def test_unlink_google_and_apple(web_ctx):
    uid, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        u.google_sub, u.apple_sub = "g1", "a1"
        db.commit()
    _post(cl, "/cuenta/formas/google/quitar")
    _post(cl, "/cuenta/formas/apple/quitar")
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        assert u.google_sub is None and u.apple_sub is None


def test_cannot_unlink_apple_when_only_relay_emails(web_ctx):
    uid, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        u.correo, u.apple_sub = "abc123@privaterelay.appleid.com", "a1"
        db.add(CorreoCuenta(usuario_id=uid, correo="xyz@privaterelay.appleid.com"))
        db.commit()
    assert "primero agrega un correo normal" in cl.get("/cuenta/formas").text
    assert _post(cl, "/cuenta/formas/apple/quitar").headers["location"].endswith("no_apple")
    with web_ctx.sesiones() as db:
        assert db.get(Usuario, uid).apple_sub == "a1"
        db.add(CorreoCuenta(usuario_id=uid, correo="real@x.com"))
        db.commit()
    assert _post(cl, "/cuenta/formas/apple/quitar").headers["location"].endswith("apple_quitada")


def test_account_deletion_removes_proofs(web_ctx):
    from web import cuenta
    uid, cl = listo(web_ctx)
    _pedir(cl, "nuevo@x.com")
    with web_ctx.sesiones() as db:
        cuenta.borrar_cuenta(db, db.get(Usuario, uid), registrar=False)
        assert db.query(PruebaCorreo).count() == 0
