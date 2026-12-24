"""Guessing sign-in codes is limited per IP and per account per day."""
from fastapi.testclient import TestClient

from web import auth
from ayudas import con_codigo, crear_usuario, post


def test_code_guesses_are_limited_per_ip(web_ctx):
    crear_usuario(web_ctx, "a@x.com")
    cl = TestClient(web_ctx.app, base_url="https://ahilallevas.test")
    post(cl, "/entrar", correo="a@x.com")
    codes = [con_codigo(cl, "a@x.com", "000000").status_code for _ in range(auth.CODIGOS_POR_IP + 2)]
    assert set(codes[:auth.CODIGOS_POR_IP]) == {400} and codes[auth.CODIGOS_POR_IP:] == [429, 429]


def test_codes_issued_per_account_are_capped_per_day(web_ctx):
    from datetime import timedelta

    from web.modelos import CodigoLogin, Usuario, ahora
    crear_usuario(web_ctx, "a@x.com")
    with web_ctx.sesiones() as db:
        u = db.query(Usuario).one()
        for i in range(auth.CODIGOS_POR_DIA):   # spread over the day, so the hourly limit is not what stops it
            db.add(CodigoLogin(usuario_id=u.id, codigo_hash=f"h{i}", expira=ahora(), creada=ahora() - timedelta(hours=2 + i % 20)))
        db.commit()
        assert auth.crear_codigo(db, "k", u) is None
        db.query(CodigoLogin).delete()
        db.commit()
        assert auth.crear_codigo(db, "k", u) is not None
