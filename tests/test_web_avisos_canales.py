"""Weekly notices (Thursday/Sunday) reach people whose only channel is the native app token."""
from datetime import timedelta

from ayudas import listo as con_plan
from web import avisos
from web.modelos import Dispositivo, Sesion, Usuario, ahora


def solo_app(ctx, uid, sid="a"):
    with ctx.sesiones() as db:
        db.get(Usuario, uid).notificaciones = True
        db.add(Sesion(id=sid * 64, usuario_id=uid, expira=ahora() + timedelta(days=5)))
        db.add(Dispositivo(usuario_id=uid, sesion_id=sid * 64, token="tok" + sid, plataforma="android"))
        db.commit()


def test_con_push_cuenta_el_token_de_la_app(ctx):
    uid, _ = con_plan(ctx)
    solo_app(ctx, uid)
    with ctx.sesiones() as db:
        assert avisos._con_push(db, "semana") == [uid]
        assert avisos._con_push(db, "domingo") == [uid]


def test_con_push_ignora_token_de_sesion_vencida(ctx):
    uid, _ = con_plan(ctx)
    solo_app(ctx, uid)
    with ctx.sesiones() as db:
        db.get(Sesion, "a" * 64).expira = ahora() - timedelta(days=1)
        db.commit()
        assert avisos._con_push(db, "semana") == []
