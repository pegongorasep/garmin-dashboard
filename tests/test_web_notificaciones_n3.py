"""N3: «ya llegó tu corrida» tras la subida del tubo. Sin red: `ctx.push_enviados`."""
import os
from datetime import timedelta

import pytest
from cryptography.hazmat.primitives.asymmetric import ec

from ayudas import paquete_chico, subir, token_tubo as token, usuario_amigo
from web import avisos, push
from web.modelos import NotificacionApagada, NotificacionEnviada, Sesion, Sincronizacion, SuscripcionPush, Usuario, ahora


@pytest.fixture
def textos(monkeypatch):
    vistos = []
    real = push.armar_payload
    monkeypatch.setattr(push, "armar_payload", lambda t, c, u, g: (vistos.append((t, c, u, g)), real(t, c, u, g))[1])
    return vistos


def hoy():
    return ahora().date() - timedelta(days=1)   # la zona de la app va 0 o 1 día detrás de UTC: esta fecha es hoy o ayer ahí


def act(ident, dia, km=5200.0, tipo="running"):
    return {"id": ident, "es_carrera": False, "startTimeLocal": f"{dia.isoformat()} 07:00:00",
            "activityType": {"typeKey": tipo}, "duration": 1800.0, "distance": km}


def paquete(*acts):
    pq = paquete_chico()
    pq["archivos"]["activities"] = list(acts)
    pq["archivos"]["activity_details"] = {}
    return pq


def listo(ctx, **kw):
    """Persona vinculada con una subida buena previa y un dispositivo suscrito."""
    uid = usuario_amigo(ctx, repo_id=777)
    cl = ctx.cliente()
    assert subir(cl, token(ctx), paquete_chico()).status_code == 200   # la primera subida (no avisa)
    k = ec.generate_private_key(ec.SECP256R1())
    with ctx.sesiones() as db:
        db.add(Sesion(id="s" * 64, usuario_id=uid, expira=ahora() + timedelta(days=5)))
        db.add(SuscripcionPush(usuario_id=uid, sesion_id="s" * 64, endpoint="https://fcm.googleapis.com/fcm/send/z",
                               p256dh=push.b64(push._punto(k.public_key())), auth=push.b64(os.urandom(16))))
        db.commit()
    return uid, cl


def test_corrida_nueva_de_hoy_avisa_con_km_una_sola_vez(ctx, textos):
    uid, cl = listo(ctx)
    r = subir(cl, token(ctx), paquete(act("n1", hoy())))
    assert r.status_code == 200 and r.json() == {"ok": True}
    assert len(ctx.push_enviados) == 1
    assert textos[-1][1] == "Ya llegó tu corrida: 5.2 km" and textos[-1][2] == "/"
    with ctx.sesiones() as db:
        clave = db.query(NotificacionEnviada).filter_by(usuario_id=uid).one().clave
    assert clave.startswith("corrida:") and "n1" not in clave
    subir(cl, token(ctx), paquete(act("n1", hoy())))   # re-subir el archivo
    subir(cl, token(ctx), paquete(act("n1", hoy(), km=5300.0)))   # Garmin corrige la misma actividad
    assert len(ctx.push_enviados) == 1


def test_varias_en_una_subida_un_solo_aviso_y_en_ingles(ctx, textos):
    uid, cl = listo(ctx)
    with ctx.sesiones() as db:
        db.get(Usuario, uid).idioma = "en"
        db.commit()
    subir(cl, token(ctx), paquete(act("n1", hoy()), act("n2", hoy())))
    assert len(ctx.push_enviados) == 1 and textos[-1][1] == "2 new runs arrived."


def test_solo_corridas_de_hoy_o_ayer(ctx):
    uid, cl = listo(ctx)
    subir(cl, token(ctx), paquete(act("v1", hoy() - timedelta(days=4)), act("c1", hoy(), tipo="cycling")))
    assert ctx.push_enviados == []


def test_primera_subida_no_avisa(ctx):
    uid = usuario_amigo(ctx, repo_id=777)
    cl = ctx.cliente()
    with ctx.sesiones() as db:
        k = ec.generate_private_key(ec.SECP256R1())
        db.add(Sesion(id="s" * 64, usuario_id=uid, expira=ahora() + timedelta(days=5)))
        db.add(SuscripcionPush(usuario_id=uid, sesion_id="s" * 64, endpoint="https://fcm.googleapis.com/fcm/send/z",
                               p256dh=push.b64(push._punto(k.public_key())), auth=push.b64(os.urandom(16))))
        db.commit()
    assert subir(cl, token(ctx), paquete(act("n1", hoy()))).status_code == 200
    assert ctx.push_enviados == []


def test_sincronizacion_pedida_desde_la_web_no_avisa_pero_la_programada_si(ctx):
    uid, cl = listo(ctx)
    with ctx.sesiones() as db:
        db.add(Sincronizacion(usuario_id=uid, tipo="normal", estado="esperando"))
        db.commit()
    subir(cl, token(ctx), paquete(act("n1", hoy())))
    assert ctx.push_enviados == []
    with ctx.sesiones() as db:
        for s in db.query(Sincronizacion).all():
            s.estado = "ok"
        db.commit()
    subir(cl, token(ctx), paquete(act("n2", hoy())))   # sin sincronización viva: llegó sola
    assert len(ctx.push_enviados) == 1


def test_interruptor_apagado_calla(ctx):
    uid, cl = listo(ctx)
    with ctx.sesiones() as db:
        db.add(NotificacionApagada(usuario_id=uid, tipo="corrida"))
        db.commit()
    subir(cl, token(ctx), paquete(act("n1", hoy())))
    assert ctx.push_enviados == []


def test_fallo_del_envio_no_cambia_la_respuesta(ctx, monkeypatch):
    uid, cl = listo(ctx)
    ctx.app.state.mandar_push = lambda envios: (_ for _ in ()).throw(RuntimeError("red"))
    r = subir(cl, token(ctx), paquete(act("n1", hoy())))
    assert r.status_code == 200 and r.json() == {"ok": True}
    monkeypatch.setattr(avisos, "corrida_llegada", lambda *a: 1 / 0)   # y si todo el aviso truena
    r = subir(cl, token(ctx), paquete(act("n2", hoy())))
    assert r.status_code == 200 and r.json() == {"ok": True}
