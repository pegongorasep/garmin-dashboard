from datetime import timedelta

from sqlalchemy import func, select

from tests.ayudas import codigo_de
from tests.test_web_app_nativa import firmar
from tests.test_web_google import activar  # noqa: F401
from web import auth, cli, cuentas_limpieza
from web.modelos import CodigoLogin, CuentaBorrada, Usuario, ahora


def _cuenta(db, correo, hace_h, **kw):
    u = Usuario(correo=correo, creado=ahora() - timedelta(hours=hace_h), **kw)
    db.add(u)
    db.commit()
    return u.id


def test_sin_verificar_vieja_se_borra_y_reciente_no(web_ctx):
    with web_ctx.sesiones() as db:
        vieja = _cuenta(db, "vieja@x.com", 25)
        nueva = _cuenta(db, "nueva@x.com", 2)
        db.add(CodigoLogin(usuario_id=vieja, codigo_hash="h", expira=ahora()))
        db.commit()
        assert cuentas_limpieza.limpiar_sin_verificar(db) == 1
        assert db.get(Usuario, vieja) is None and db.get(Usuario, nueva) is not None
        assert db.scalar(select(func.count()).select_from(CodigoLogin)) == 0
        assert db.scalar(select(func.count()).select_from(CuentaBorrada)) == 0   # nunca entró: no cuenta como cuenta borrada


def test_verificada_y_admin_no_se_tocan(web_ctx):
    with web_ctx.sesiones() as db:
        ver = _cuenta(db, "ver@x.com", 100, verificado=ahora())
        adm = _cuenta(db, "adm@x.com", 100, es_admin=True)
        assert cuentas_limpieza.limpiar_sin_verificar(db) == 0
        assert db.get(Usuario, ver) and db.get(Usuario, adm)


def test_entrar_por_codigo_verifica(web_ctx):
    cl = web_ctx.cliente()
    cl.post("/api/app/codigo", content='{"correo": "c@x.com"}')
    with web_ctx.sesiones() as db:
        assert auth.buscar_por_correo(db, "c@x.com").verificado is None
    c = codigo_de(web_ctx)
    assert cl.post("/api/app/entrar", content=f'{{"correo": "c@x.com", "codigo": "{c}"}}').status_code == 200
    with web_ctx.sesiones() as db:
        u = auth.buscar_por_correo(db, "c@x.com")
        assert u.verificado is not None
        u.creado = ahora() - timedelta(days=3)
        db.commit()
        assert cuentas_limpieza.limpiar_sin_verificar(db) == 0


def test_google_verifica(web_ctx):
    activar(web_ctx)
    cl = web_ctx.cliente()
    n = cl.get("/api/app/nonce").json()["nonce"]
    assert cl.post("/api/app/google", content=f'{{"id_token": "{firmar(nonce=n)}", "nonce": "{n}"}}').status_code == 200
    with web_ctx.sesiones() as db:
        assert auth.buscar_por_correo(db, "g@x.com").verificado is not None


def test_comando_y_crear_admin(web_ctx, capsys):
    with web_ctx.sesiones() as db:
        _cuenta(db, "vieja@x.com", 30)
        assert auth.crear_admin(db, "a@x.com").verificado is not None
    assert cli.main(["limpiar-cuentas"], settings=web_ctx.settings, motor=web_ctx.motor) == 0
    assert "1" in capsys.readouterr().out
