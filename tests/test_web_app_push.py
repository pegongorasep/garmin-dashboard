"""N3: /api/app/dispositivo (registrar, reasignar, borrar) y el envío por FCM (transporte falso, sin red)."""
import json
from datetime import timedelta

import pytest
from sqlalchemy import select

from ayudas import listo
from web import auth, push
from web.modelos import Dispositivo, NotificacionApagada, Sesion, Usuario, ahora

TOKEN = "t" * 40


def reg(cl, token=TOKEN, plataforma="android"):
    return cl.post("/api/app/dispositivo", content=json.dumps({"token_fcm": token, "plataforma": plataforma}))


def dispositivos(ctx):
    with ctx.sesiones() as db:
        return [(d.usuario_id, d.token, d.plataforma) for d in db.scalars(select(Dispositivo).order_by(Dispositivo.id))]


def con_sesion(ctx, uid, cl):
    """La sesión del cliente (o una nueva) con vigencia, y el usuario con notificaciones encendidas."""
    with ctx.sesiones() as db:
        db.get(Usuario, uid).notificaciones = True
        db.commit()
    return auth.hash_token(cl.cookies.get(auth.COOKIE_SESION))


def mandar(ctx, uid, tipo="social", urgente=False):
    with ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        return push.notificar(db, ctx.settings, u, tipo, lambda i: ("Título", "Cuerpo"), "/#x", "tag-1", mandar=ctx.app.state.mandar_push, urgente=urgente)


def test_registrar_y_borrar(web_ctx):
    uid, cl = listo(web_ctx)
    assert reg(cl).status_code == 200
    assert reg(cl).status_code == 200   # idempotente
    assert dispositivos(web_ctx) == [(uid, TOKEN, "android")]
    assert reg(cl, plataforma="windows").status_code == 400
    assert reg(cl, token="corto").status_code == 400
    assert cl.request("DELETE", "/api/app/dispositivo", content=json.dumps({"token_fcm": TOKEN})).status_code == 200
    assert dispositivos(web_ctx) == []


def test_sin_sesion_401(web_ctx):
    cl = web_ctx.cliente()
    r = reg(cl)
    assert r.status_code == 401 and r.json() == {"error": "sesion"}
    assert cl.request("DELETE", "/api/app/dispositivo", content="{}").status_code == 401


def test_reasigna_y_borrar_solo_si_es_suyo(web_ctx):
    uid1, c1 = listo(web_ctx)
    uid2, c2 = listo(web_ctx, "b@x.com")
    reg(c1)
    c2.request("DELETE", "/api/app/dispositivo", content=json.dumps({"token_fcm": TOKEN}))
    assert dispositivos(web_ctx) == [(uid1, TOKEN, "android")]   # no era de ella
    reg(c2, plataforma="ios")
    assert dispositivos(web_ctx) == [(uid2, TOKEN, "ios")]


def test_cerrar_sesion_borra_el_dispositivo(web_ctx):
    uid, cl = listo(web_ctx)
    reg(cl)
    with web_ctx.sesiones() as db:
        auth.cerrar_sesion(db, cl.cookies.get(auth.COOKIE_SESION))
    assert dispositivos(web_ctx) == []


def test_se_manda_por_fcm(web_ctx):
    web_ctx.settings.fcm_proyecto = "mi-proyecto"
    uid, cl = listo(web_ctx)
    con_sesion(web_ctx, uid, cl)
    reg(cl)
    assert mandar(web_ctx, uid, urgente=True) == 1
    e = web_ctx.push_enviados[0]
    assert e.fcm and e.endpoint == "https://fcm.googleapis.com/v1/projects/mi-proyecto/messages:send"
    m = json.loads(e.cuerpo)["message"]
    assert m["token"] == TOKEN and m["notification"] == {"title": "Título", "body": "Cuerpo"}
    assert m["data"] == {"url": "/#x", "tipo": "social", "tag": "tag-1"}
    assert m["android"]["priority"] == "HIGH" and m["android"]["notification"] == {"tag": "tag-1"}
    assert m["apns"]["headers"]["apns-collapse-id"] == "tag-1"


def test_tipo_apagado_no_manda(web_ctx):
    web_ctx.settings.fcm_proyecto = "p"
    uid, cl = listo(web_ctx)
    con_sesion(web_ctx, uid, cl)
    reg(cl)
    with web_ctx.sesiones() as db:
        db.add(NotificacionApagada(usuario_id=uid, tipo="social"))
        db.commit()
    assert mandar(web_ctx, uid) == 0 and web_ctx.push_enviados == []


def test_sin_proyecto_no_manda(web_ctx):
    uid, cl = listo(web_ctx)
    con_sesion(web_ctx, uid, cl)
    reg(cl)
    assert mandar(web_ctx, uid) == 0 and web_ctx.push_enviados == []


def test_sesion_vencida_no_manda(web_ctx):
    web_ctx.settings.fcm_proyecto = "p"
    uid, cl = listo(web_ctx)
    sid = con_sesion(web_ctx, uid, cl)
    reg(cl)
    with web_ctx.sesiones() as db:
        db.get(Sesion, sid).expira = ahora() - timedelta(days=1)
        db.commit()
    assert mandar(web_ctx, uid) == 0


@pytest.mark.parametrize("codigo", [404])
def test_token_invalido_se_borra(web_ctx, codigo):
    web_ctx.settings.fcm_proyecto = "p"
    uid, cl = listo(web_ctx)
    con_sesion(web_ctx, uid, cl)
    reg(cl)
    web_ctx.push_codigos.append(codigo)
    assert mandar(web_ctx, uid) == 0
    assert dispositivos(web_ctx) == []


@pytest.mark.parametrize("texto,esperado", [
    ('{"error":{"status":"INVALID_ARGUMENT","details":[{"errorCode":"UNREGISTERED"}]}}', 404),
    ('{"error":{"status":"INVALID_ARGUMENT"}}', 400),   # puede ser el mensaje, no el token: no se borra
])
def test_respuesta_fcm_400(monkeypatch, texto, esperado):
    class R:
        status_code, text = 400, texto

    class C:
        def post(self, *a, **k):
            return R()

    monkeypatch.setattr(push, "token_acceso", lambda c=None: "tok")
    assert push._uno(C(), push.Envio("u", {}, b"{}", fcm=True)) == esperado
