"""N1: Web Push (cifrado RFC 8291, VAPID, hosts, suscripciones ligadas a la sesión, interruptores, dedupe, borrado). Sin red."""
import json
import os
import time
from pathlib import Path

import httpx
import jwt
import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from cryptography.hazmat.primitives.asymmetric import ec

from ayudas import csrf_de, listo
from web import auth, push
from web.modelos import Coach, NotificacionApagada, NotificacionEnviada, Sesion, SuscripcionPush, Usuario, ahora

ENDPOINT = "https://fcm.googleapis.com/fcm/send/abc123"
SITE = Path(__file__).resolve().parent.parent / "site"


def llaves():
    """(p256dh, auth) válidos en base64url, como los da un navegador."""
    k = ec.generate_private_key(ec.SECP256R1())
    return push.b64(push._punto(k.public_key())), push.b64(os.urandom(16))


def suscribir_http(cl, endpoint=ENDPOINT, p256dh=None, auth_=None, csrf=True):
    p, a = llaves()
    datos = {"endpoint": endpoint, "p256dh": p256dh or p, "auth": auth_ or a}
    if csrf:
        datos["csrf"] = csrf_de(cl.get("/notificaciones").text)
    return cl.post("/notificaciones/suscribir", data=datos)


def sesion_de(cl):
    return auth.hash_token(cl.cookies.get(auth.COOKIE_SESION))


def texto(idioma):
    return ("Titulo " + idioma, "Cuerpo")


def usuario(ctx, db, uid):
    return db.get(Usuario, uid)


# --- cifrado y VAPID ---

def test_cifrado_vector_rfc8291_apendice_a():
    efimera = ec.derive_private_key(int.from_bytes(push.desb64("yfWPiYE-n46HLnH0KqZOF1fJJU3MYrct3AELtAQ-oRw"), "big"), ec.SECP256R1())
    cuerpo = push.cifrar(b"When I grow up, I want to be a watermelon",
                         push.desb64("BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4"),
                         push.desb64("BTBZMqHH6r4Tts7J_aSIgg"), sal=push.desb64("DGv6ra1nlYgDCS1FRnbzlw"), efimera=efimera)
    assert push.b64(cuerpo) == ("DGv6ra1nlYgDCS1FRnbzlwAAEABBBP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A_"
                                "yl95bQpu6cVPTpK4Mqgkf1CXztLVBSt2Ks3oZwbuwXPXLWyouBWLVWGNWQexSgSxsj_Qulcy4a-fN")


def test_payload_corto_y_solo_rutas_propias():
    b = push.armar_payload("t" * 500, "c" * 5000, "https://malo.example/x", "tag")
    d = json.loads(b)
    assert len(b) < 3000 and d["url"] == "/" and len(d["titulo"]) == 80
    for mala in ("//malo.example", "/\\malo", "/a b", "javascript:alert(1)", ""):
        assert json.loads(push.armar_payload("t", "c", mala, "x"))["url"] == "/"
    assert json.loads(push.armar_payload("t", "c", "/plan", "x"))["url"] == "/plan"


def test_vapid_derivada_estable_y_jwt_verificable(web_ctx):
    s = web_ctx.settings
    assert push.clave_publica(s) == push.clave_publica(s)
    otra = type(s)(database_url="sqlite://", secret_key="otra", base_url=s.base_url)
    assert push.clave_publica(otra) != push.clave_publica(s)
    cab = push.cabecera_vapid(s, "https://web.push.apple.com/QAbc", ahora_ts=int(time.time()))
    assert cab.startswith("vapid t=") and f"k={push.clave_publica(s)}" in cab
    token = cab.split("t=")[1].split(",")[0]
    pub = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), push.desb64(push.clave_publica(s)))
    d = jwt.decode(token, pub, algorithms=["ES256"], audience="https://web.push.apple.com")
    assert d["sub"] == s.base_url and d["sub"].startswith("https://") and "@" not in d["sub"]
    assert 0 < d["exp"] - time.time() <= 12 * 3600


def test_escalar_vapid_siempre_en_rango():
    for k in ("a", "b", "c" * 40):
        assert 1 <= push.llave_vapid(k).private_numbers().private_value < push.ORDEN_P256


# --- hosts y llaves ---

@pytest.mark.parametrize("url", [
    "https://fcm.googleapis.com/fcm/send/x", "https://updates.push.services.mozilla.com/wpush/v2/x",
    "https://web.push.apple.com/Qx", "https://a.b.push.apple.com/x", "https://wns2-par02p.notify.windows.com/w/?token=x"])
def test_hosts_buenos(url):
    assert push.host_permitido(url)


@pytest.mark.parametrize("url", [
    "http://fcm.googleapis.com/x", "https://fcm.googleapis.com:8443/x", "https://user@fcm.googleapis.com/x",
    "https://user:pw@fcm.googleapis.com/x", "https://evilpush.apple.com.x/x", "https://xpush.apple.com/x", "https://push.apple.com/x",
    "https://evil.com/.push.apple.com", "https://evil.com\\@fcm.googleapis.com/x", "https://fcm.googleapis.com.evil.com/x",
    "https://127.0.0.1/x", "https://localhost/x", "https://fcm.googleapis.com./x", "https://notify.windows.com/x", "ftp://fcm.googleapis.com/x",
    "https://fcm.googleapis.com/" + "a" * 1000, "https://fcm.googleapis.com/x y", "https://FCM.googleapis.com/x", "", None])
def test_hosts_malos(url):
    assert not push.host_permitido(url)


def test_llaves_invalidas():
    p, a = llaves()
    push.llave_publica_valida(p), push.auth_valido(a)
    for mala in ("", "AAAA", push.b64(b"\x04" + b"\x01" * 64), push.b64(b"\x02" + b"\x00" * 64), "no es base64!!"):
        with pytest.raises(ValueError):
            push.llave_publica_valida(mala)
    for mala in ("", push.b64(os.urandom(15)), push.b64(os.urandom(17)), "x$y"):
        with pytest.raises(ValueError):
            push.auth_valido(mala)


# --- suscribir ---

def test_suscribir_exige_sesion_csrf_y_datos_validos(web_ctx):
    uid, cl = listo(web_ctx)
    assert suscribir_http(cl, csrf=False).status_code == 403
    assert suscribir_http(cl, endpoint="https://evil.example/x").status_code == 422
    assert suscribir_http(cl, endpoint="https://fcm.googleapis.com:444/x").status_code == 422
    assert suscribir_http(cl, p256dh=push.b64(b"\x04" + b"\x01" * 64)).status_code == 422
    assert suscribir_http(cl, auth_="AAAA").status_code == 422
    anon = web_ctx.cliente()
    r = anon.post("/notificaciones/suscribir", data={"csrf": csrf_de(anon.get("/entrar").text), "endpoint": ENDPOINT})
    assert r.status_code == 401
    with web_ctx.sesiones() as db:
        assert db.query(SuscripcionPush).count() == 0
    assert suscribir_http(cl).status_code == 200
    with web_ctx.sesiones() as db:
        f = db.query(SuscripcionPush).one()
        assert f.usuario_id == uid and f.sesion_id == sesion_de(cl)


def test_endpoint_cambia_de_dueno_y_maximo_diez(web_ctx):
    uid_a, a = listo(web_ctx, "a@x.com")
    uid_b, b = listo(web_ctx, "b@x.com")
    assert suscribir_http(a).status_code == 200 and suscribir_http(b).status_code == 200
    with web_ctx.sesiones() as db:
        f = db.query(SuscripcionPush).one()
        assert f.usuario_id == uid_b and f.sesion_id == sesion_de(b)
    for i in range(12):
        assert suscribir_http(a, endpoint=f"https://fcm.googleapis.com/fcm/send/n{i}").status_code == 200
    with web_ctx.sesiones() as db:
        mios = [f.endpoint for f in db.query(SuscripcionPush).filter_by(usuario_id=uid_a)]
        assert len(mios) == 10 and mios[-1].endswith("n11") and not any(e.endswith(("n0", "n1")) for e in mios)


def cuenta_de(ctx, uid):
    with ctx.sesiones() as db:
        return db.get(Usuario, uid).notificaciones


def poner(cl, si):
    return cl.post("/notificaciones/cuenta", data={"csrf": csrf_de(cl.get("/notificaciones").text), **({"encendidas": "1"} if si else {})})


def automatica(cl, endpoint=ENDPOINT):
    """Lo que manda la app al abrirse, sin tocar nada."""
    p, a = llaves()
    return cl.post("/notificaciones/suscribir", data={"csrf": csrf_de(cl.get("/notificaciones").text), "endpoint": endpoint, "p256dh": p, "auth": a, "auto": "1"})


def filas(ctx):
    with ctx.sesiones() as db:
        return [(f.usuario_id, f.endpoint, f.sesion_id) for f in db.query(SuscripcionPush).order_by(SuscripcionPush.id)]


# --- el interruptor de la cuenta ---

def test_interruptor_tres_estados_y_apagar_no_borra(web_ctx):
    uid, cl = listo(web_ctx)
    assert cuenta_de(web_ctx, uid) is None and 'data-notif="sin_elegir"' in cl.get("/").text
    assert suscribir_http(cl).status_code == 200   # un toque: suscribe y enciende la cuenta
    assert cuenta_de(web_ctx, uid) is True and 'data-notif="encendidas"' in cl.get("/").text
    assert poner(cl, False).headers["location"] == "/notificaciones?ok=cuenta"
    assert cuenta_de(web_ctx, uid) is False and len(filas(web_ctx)) == 1 and 'data-notif="apagadas"' in cl.get("/").text
    with web_ctx.sesiones() as db:
        mandar, visto = mandar_con([])
        for tipo in (*push.TIPOS, "prueba"):
            assert push.notificar(db, web_ctx.settings, db.get(Usuario, uid), tipo, texto, "/", "t", mandar=mandar) == 0
        assert not visto
    assert cl.post("/notificaciones/prueba", data={"csrf": csrf_de(cl.get("/notificaciones").text)}).headers["location"] == "/notificaciones?error=apagadas"
    assert web_ctx.push_enviados == [] and "Enciende las notificaciones" in cl.get("/notificaciones?error=apagadas").text
    assert poner(cl, True).status_code == 303
    with web_ctx.sesiones() as db:
        mandar, visto = mandar_con([])
        assert push.notificar(db, web_ctx.settings, db.get(Usuario, uid), "social", texto, "/", "t", mandar=mandar) == 1   # la fila seguía ahí


def test_nunca_elegido_no_recibe_nada(web_ctx):
    uid, cl = preparar(web_ctx)
    with web_ctx.sesiones() as db:
        db.get(Usuario, uid).notificaciones = None
        db.commit()
        mandar, visto = mandar_con([])
        assert push.notificar(db, web_ctx.settings, db.get(Usuario, uid), "prueba", texto, "/", "t", mandar=mandar) == 0 and not visto


def test_llega_a_todos_los_dispositivos_con_sesion(web_ctx):
    from ayudas import entrar
    uid, cl = listo(web_ctx)
    otra = entrar(web_ctx, web_ctx.cliente(), "a@x.com")
    suscribir_http(cl)
    assert automatica(otra, "https://fcm.googleapis.com/fcm/send/otra").json() == {"ok": True, "activa": True}
    with web_ctx.sesiones() as db:
        mandar, visto = mandar_con([])
        assert push.notificar(db, web_ctx.settings, db.get(Usuario, uid), "social", texto, "/", "t", mandar=mandar) == 2


def test_interruptor_exige_sesion_y_csrf_y_responde_json(web_ctx):
    uid, cl = listo(web_ctx)
    assert cl.post("/notificaciones/cuenta", data={"encendidas": "1"}).status_code == 403
    anon = web_ctx.cliente()
    token = csrf_de(anon.get("/entrar").text)
    assert anon.post("/notificaciones/cuenta", data={"csrf": token, "encendidas": "1"}).headers["location"] == "/entrar"
    json_ = {"Accept": "application/json"}
    assert anon.post("/notificaciones/cuenta", data={"csrf": token}, headers=json_).status_code == 401
    r = cl.post("/notificaciones/cuenta", data={"csrf": csrf_de(cl.get("/notificaciones").text), "encendidas": "1"}, headers=json_)
    assert r.json() == {"ok": True, "estado": "encendidas"}
    r = cl.post("/notificaciones/cuenta", data={"csrf": csrf_de(cl.get("/notificaciones").text), "encendidas": "0"}, headers=json_)
    assert r.json() == {"ok": True, "estado": "apagadas"}


def test_suscripcion_invalida_no_enciende(web_ctx):
    uid, cl = listo(web_ctx)
    assert suscribir_http(cl, auth_="AAAA").status_code == 422
    assert cuenta_de(web_ctx, uid) is None


@pytest.mark.parametrize("antes", [None, False])
def test_automatica_sin_encender_no_guarda_ni_enciende(web_ctx, antes):
    uid, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:
        db.get(Usuario, uid).notificaciones = antes
        db.commit()
    assert automatica(cl).json() == {"ok": True, "activa": False}
    assert filas(web_ctx) == [] and cuenta_de(web_ctx, uid) is antes


@pytest.mark.parametrize("antes", [None, False])
def test_equipo_compartido_sin_encender_libera_la_de_otra_cuenta(web_ctx, antes):
    uid_a, a = preparar(web_ctx, "a@x.com")
    uid_b, b = listo(web_ctx, "b@x.com")
    suscribir_http(a, endpoint="https://fcm.googleapis.com/fcm/send/otro-aparato")
    with web_ctx.sesiones() as db:
        db.get(Usuario, uid_b).notificaciones = antes
        db.commit()
    assert automatica(b).json()["activa"] is False
    assert [f[:2] for f in filas(web_ctx)] == [(uid_a, "https://fcm.googleapis.com/fcm/send/otro-aparato")]
    assert cuenta_de(web_ctx, uid_a) is True and cuenta_de(web_ctx, uid_b) is antes


def test_automatica_apagada_conserva_las_propias(web_ctx):
    uid, cl = preparar(web_ctx)
    poner(cl, False)
    antes = filas(web_ctx)
    assert automatica(cl).json()["activa"] is False and filas(web_ctx) == antes


def test_equipo_compartido_encendida_se_queda_el_endpoint(web_ctx):
    uid_a, a = preparar(web_ctx, "a@x.com")
    uid_b, b = listo(web_ctx, "b@x.com")
    poner(b, True)
    assert automatica(b).json()["activa"] is True
    assert filas(web_ctx) == [(uid_b, ENDPOINT, sesion_de(b))]


def test_automatica_repara_sesion_vencida_y_fila_borrada(web_ctx):
    uid, cl = preparar(web_ctx)
    with web_ctx.sesiones() as db:
        db.execute(SuscripcionPush.__table__.update().values(sesion_id="vieja"))
        db.commit()
    assert automatica(cl).json()["activa"] is True and filas(web_ctx) == [(uid, ENDPOINT, sesion_de(cl))]
    with web_ctx.sesiones() as db:
        db.query(SuscripcionPush).delete()
        db.commit()
    assert automatica(cl).json()["activa"] is True and filas(web_ctx) == [(uid, ENDPOINT, sesion_de(cl))]


def test_repetir_la_misma_suscripcion_no_escribe(web_ctx):
    uid, cl = listo(web_ctx)
    p, a = llaves()
    suscribir_http(cl, p256dh=p, auth_=a)
    with web_ctx.sesiones() as db:
        antes = db.query(SuscripcionPush).one().creada
    suscribir_http(cl, p256dh=p, auth_=a)
    with web_ctx.sesiones() as db:
        assert db.query(SuscripcionPush).one().creada == antes


def test_salir_y_volver_a_entrar_se_resuscribe_sin_tocar_el_interruptor(web_ctx):
    from ayudas import entrar
    uid, cl = preparar(web_ctx)
    cl.post("/salir", data={"csrf": csrf_de(cl.get("/salir").text)})
    assert filas(web_ctx) == [] and cuenta_de(web_ctx, uid) is True
    otra = entrar(web_ctx, web_ctx.cliente(), "a@x.com")
    assert automatica(otra).json()["activa"] is True and filas(web_ctx) == [(uid, ENDPOINT, sesion_de(otra))]


def test_el_coach_no_ve_la_cuenta_en_la_pagina_de_su_atleta(web_ctx):
    uid_a, atleta = listo(web_ctx, "atleta@x.com")
    uid_c, coach = listo(web_ctx, "coach@x.com")
    with web_ctx.sesiones() as db:
        db.add(Coach(atleta_id=uid_a, coach_id=uid_c))
        db.commit()
    r = coach.get(f"/a/{uid_a}/")
    assert r.status_code == 200 and "data-notif" not in r.text   # el token CSRF sí va: el sitio nunca suscribe al coach (ver notif.js)


def test_las_rutas_de_un_solo_dispositivo_ya_no_existen(web_ctx):
    _, cl = preparar(web_ctx)
    tok = {"csrf": csrf_de(cl.get("/notificaciones").text), "endpoint": ENDPOINT}
    for ruta in ("/notificaciones/baja", "/notificaciones/estado"):
        assert cl.post(ruta, data=tok).status_code in (404, 405)
    assert len(filas(web_ctx)) == 1


def test_salir_borra_las_suscripciones_de_esa_sesion(web_ctx):
    uid, cl = listo(web_ctx)
    otra = web_ctx.cliente()
    from ayudas import entrar
    entrar(web_ctx, otra, "a@x.com")
    suscribir_http(cl)
    suscribir_http(otra, endpoint="https://fcm.googleapis.com/fcm/send/otra")
    cl.post("/salir", data={"csrf": csrf_de(cl.get("/salir").text)})
    with web_ctx.sesiones() as db:
        assert [f.endpoint for f in db.query(SuscripcionPush)] == ["https://fcm.googleapis.com/fcm/send/otra"]


# --- notificar ---

def preparar(web_ctx, correo="a@x.com", **extra):
    uid, cl = listo(web_ctx, correo)
    suscribir_http(cl, **extra)
    return uid, cl


def mandar_con(codigos):
    visto = []

    def f(envios):
        visto.extend(envios)
        return [codigos.pop(0) if codigos else 201 for _ in envios]
    return f, visto


def test_notificar_manda_cifrado_con_vapid_y_en_el_idioma_de_la_cuenta(web_ctx):
    uid, cl = preparar(web_ctx)
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        u.idioma = "en"
        db.commit()
        mandar, visto = mandar_con([])
        idiomas = []
        assert push.notificar(db, web_ctx.settings, u, "social", lambda i: idiomas.append(i) or texto(i), "/", "t1", mandar=mandar) == 1
    assert idiomas == ["en"]
    e = visto[0]
    assert e.endpoint == ENDPOINT and e.cabeceras["Content-Encoding"] == "aes128gcm" and e.cabeceras["Authorization"].startswith("vapid t=")
    assert e.cuerpo[16:20] == b"\x00\x00\x10\x00" and e.cuerpo[20] == 65 and len(e.cuerpo) < 400   # sal(16) + rs(4096) + idlen(65)
    assert b"Titulo" not in e.cuerpo   # cifrado: el texto no viaja en claro


def test_interruptor_apagado_no_manda(web_ctx):
    uid, cl = preparar(web_ctx)
    cl.post("/notificaciones/tipos", data={"csrf": csrf_de(cl.get("/notificaciones").text), "coach": "1", "corrida": "1", "semana": "1", "domingo": "1", "grupo": "1", "grupo_hitos": "1", "chat": "1", "mencion": "1", "invitacion_grupo": "1"})
    with web_ctx.sesiones() as db:
        assert [n.tipo for n in db.query(NotificacionApagada)] == ["social"]
        u = db.get(Usuario, uid)
        mandar, visto = mandar_con([])
        assert push.notificar(db, web_ctx.settings, u, "social", texto, "/", "t", mandar=mandar) == 0
        assert push.notificar(db, web_ctx.settings, u, "coach", texto, "/", "t", mandar=mandar) == 1
        assert push.notificar(db, web_ctx.settings, u, "social", texto, "/", "t", mandar=mandar) == 0
    assert len(visto) == 1


def test_dedupe_por_clave(web_ctx):
    uid, _ = preparar(web_ctx)
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        mandar, visto = mandar_con([])
        assert push.notificar(db, web_ctx.settings, u, "corrida", texto, "/", "t", clave="c1", mandar=mandar) == 1
        assert push.notificar(db, web_ctx.settings, u, "corrida", texto, "/", "t", clave="c1", mandar=mandar) == 0
        assert push.notificar(db, web_ctx.settings, u, "corrida", texto, "/", "t", clave="c2", mandar=mandar) == 1
        assert push.notificar(db, web_ctx.settings, u, "corrida", texto, "/", "t", mandar=mandar) == 1   # sin clave no se deduplica
        assert push.notificar(db, web_ctx.settings, u, "corrida", texto, "/", "t", mandar=mandar) == 1
        assert db.query(NotificacionEnviada).count() == 2
    assert len(visto) == 4


@pytest.mark.parametrize("codigo", [404, 410, 403])
def test_codigo_de_suscripcion_muerta_la_borra(web_ctx, codigo):
    uid, _ = preparar(web_ctx)
    with web_ctx.sesiones() as db:
        mandar, _ = mandar_con([codigo])
        assert push.notificar(db, web_ctx.settings, db.get(Usuario, uid), "social", texto, "/", "t", mandar=mandar) == 0
        assert db.query(SuscripcionPush).count() == 0


def test_otros_codigos_la_conservan(web_ctx):
    uid, _ = preparar(web_ctx)
    with web_ctx.sesiones() as db:
        for c in (500, 429, None):
            mandar, _ = mandar_con([c])
            assert push.notificar(db, web_ctx.settings, db.get(Usuario, uid), "social", texto, "/", "t", mandar=mandar) == 0
        assert db.query(SuscripcionPush).count() == 1


def test_notificar_nunca_lanza(web_ctx):
    uid, _ = preparar(web_ctx)

    def truena(envios):
        raise RuntimeError("red caída")
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        assert push.notificar(db, web_ctx.settings, u, "social", texto, "/", "t", mandar=truena) == 0
        assert push.notificar(db, web_ctx.settings, u, "tipo-raro", texto, "/", "t") == 0
        assert push.notificar(db, web_ctx.settings, u, "social", lambda i: 1 / 0, "/", "t") == 0
        assert db.query(SuscripcionPush).count() == 1


def test_sesion_cerrada_o_vencida_no_recibe(web_ctx):
    uid, cl = preparar(web_ctx)
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        mandar, visto = mandar_con([])
        s = db.get(Sesion, sesion_de(cl))
        s.expira = ahora() - push.timedelta(days=1)
        db.commit()
        assert push.notificar(db, web_ctx.settings, u, "social", texto, "/", "t", mandar=mandar) == 0
        s.expira = ahora() + push.timedelta(days=1)
        db.commit()
        assert push.notificar(db, web_ctx.settings, u, "social", texto, "/", "t", mandar=mandar) == 1
        db.delete(s)
        db.commit()
        assert push.notificar(db, web_ctx.settings, u, "social", texto, "/", "t", mandar=mandar) == 0
    assert len(visto) == 1


def test_host_malo_guardado_no_se_llama_y_se_borra(web_ctx):
    uid, _ = preparar(web_ctx)
    with web_ctx.sesiones() as db:
        db.query(SuscripcionPush).update({"endpoint": "https://evil.example/x"})
        db.commit()
        mandar, visto = mandar_con([])
        assert push.notificar(db, web_ctx.settings, db.get(Usuario, uid), "social", texto, "/", "t", mandar=mandar) == 0
        assert not visto and db.query(SuscripcionPush).count() == 0


def test_en_local_no_manda(web_ctx):
    uid, _ = preparar(web_ctx)
    web_ctx.settings.base_url = "http://localhost:8000"
    with web_ctx.sesiones() as db:
        mandar, visto = mandar_con([])
        assert push.notificar(db, web_ctx.settings, db.get(Usuario, uid), "social", texto, "/", "t", mandar=mandar) == 0
    assert not visto


def test_mandar_http_sin_redirecciones_y_red_caida(monkeypatch):
    llamadas = []

    def h(request):
        llamadas.append(str(request.url))
        if request.url.path == "/redir":
            return httpx.Response(302, headers={"location": "https://evil.example/x"})
        if request.url.path == "/cae":
            raise httpx.ConnectError("sin red")
        return httpx.Response(201)
    real = httpx.Client
    monkeypatch.setattr(push.httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(h), **kw))
    e = lambda p: push.Envio("https://fcm.googleapis.com" + p, {}, b"x")
    assert push.mandar_http([e("/ok"), e("/redir"), e("/cae")]) == [201, 302, None]
    assert llamadas and all("evil" not in u for u in llamadas)
    assert push.mandar_http([]) == []


# --- página, prueba, cuenta ---

def test_pagina_y_liga_desde_ajustes(web_ctx):
    _, cl = listo(web_ctx)
    r = cl.get("/notificaciones")
    assert r.status_code == 200 and f'data-clave="{push.clave_publica(web_ctx.settings)}"' in r.text and "/estaticos/notificaciones.js" in r.text
    assert r.text.index("/notif.js") < r.text.index("/estaticos/notificaciones.js") and cl.get("/notif.js").status_code == 200
    assert 'id="notif-encendidas"' in r.text and 'action="/notificaciones/cuenta"' in r.text and 'data-estado="sin_elegir"' in r.text
    assert "Activar en este dispositivo" not in r.text and "Desactivar aquí" not in r.text and "Actívalas en este dispositivo" in r.text
    assert f'data-notif-clave="{push.clave_publica(web_ctx.settings)}"' in cl.get("/").text
    assert 'href="/notificaciones"' in cl.get("/ajustes/inicio").text
    assert web_ctx.cliente().get("/notificaciones").status_code == 303
    assert "Content-Security-Policy" in r.headers and "script-src 'self'" in r.headers["Content-Security-Policy"]
    assert cl.get("/estaticos/notificaciones.js").status_code == 200


def test_tipos_exigen_csrf(web_ctx):
    _, cl = listo(web_ctx)
    cl.get("/notificaciones")
    assert cl.post("/notificaciones/tipos", data={"social": "1"}).status_code == 403
    assert cl.post("/notificaciones/prueba", data={}).status_code == 403


def test_prueba_va_a_mis_dispositivos_con_limite(web_ctx):
    uid_a, a = preparar(web_ctx, "a@x.com")
    uid_b, b = preparar(web_ctx, "b@x.com", endpoint="https://fcm.googleapis.com/fcm/send/de-b")
    pedir = lambda: a.post("/notificaciones/prueba", data={"csrf": csrf_de(a.get("/notificaciones").text)})
    r = pedir()
    assert r.headers["location"] == "/notificaciones?ok=prueba"
    assert [e.endpoint for e in web_ctx.push_enviados] == [ENDPOINT]   # solo el de ella
    assert pedir().headers["location"] == "/notificaciones?error=espera"
    assert len(web_ctx.push_enviados) == 1
    web_ctx.app.state.push_prueba.clear()
    web_ctx.push_codigos.append(500)
    assert pedir().headers["location"] == "/notificaciones?error=prueba"


def test_descarga_y_borrado_de_cuenta(web_ctx):
    import io
    import zipfile
    uid, cl = preparar(web_ctx)
    with web_ctx.sesiones() as db:
        db.add_all([NotificacionApagada(usuario_id=uid, tipo="social"), NotificacionEnviada(usuario_id=uid, clave="k")])
        db.commit()
    z = zipfile.ZipFile(io.BytesIO(cl.get("/privacidad/mis-datos/descargar").content))
    crudo = z.read("notificaciones.json").decode()
    d = json.loads(crudo)
    assert d["preferencia"] == "encendidas" and d["apagadas"] == ["social"] and len(d["dispositivos"]) == 1
    assert "fcm.googleapis" not in crudo and "p256dh" not in crudo
    cl.post("/privacidad/mis-datos/borrar", data={"csrf": csrf_de(cl.get("/privacidad/mis-datos").text), "confirmar": "BORRAR"})
    with web_ctx.sesiones() as db:
        assert db.query(SuscripcionPush).count() == db.query(NotificacionApagada).count() == db.query(NotificacionEnviada).count() == 0


def test_reiniciar_cuenta_de_prueba_borra_lo_de_notificaciones(web_ctx):
    from web import datos_prueba
    uid, _ = preparar(web_ctx)
    with web_ctx.sesiones() as db:
        db.add(NotificacionApagada(usuario_id=uid, tipo="coach"))
        db.commit()
        assert db.get(Usuario, uid).notificaciones is True
        datos_prueba.reiniciar(db, db.get(Usuario, uid))
        assert db.query(SuscripcionPush).count() == db.query(NotificacionApagada).count() == 0
        assert db.get(Usuario, uid).notificaciones is None


def test_privacidad_menciona_notificaciones_sin_subir_la_version(web_ctx):
    from web.privacidad import VERSION_AVISO
    assert VERSION_AVISO == "2026-12.3"
    assert "Notificaciones:" in web_ctx.cliente().get("/privacidad").text


# --- service worker ---

def test_sw_push_y_click_seguros():
    sw = (SITE / "sw.js").read_text(encoding="utf-8")
    assert 'addEventListener("push"' in sw and 'addEventListener("notificationclick"' in sw
    push_js = sw[sw.index('addEventListener("push"'):sw.index('addEventListener("notificationclick"')]
    assert "showNotification" in push_js and "catch" in push_js and "waitUntil" in push_js
    click = sw[sw.index('addEventListener("notificationclick"'):]
    assert "PROPIA" in click and "openWindow" in click
    assert "(?!\\/)" in sw   # nada de «//»


# --- la migración ---

def test_migracion_0026_marca_encendidas_a_quien_tenia_suscripcion(tmp_path):
    raiz = SITE.parent
    eng = sa.create_engine(f"sqlite:///{tmp_path / 'm.db'}")
    cfg = Config(str(raiz / "web" / "alembic.ini"))
    cfg.set_main_option("script_location", str(raiz / "web" / "alembic"))
    with eng.begin() as con:
        cfg.attributes["connection"] = con
        command.upgrade(cfg, "0025")
        for correo in ("con@x.com", "sin@x.com", "dos@x.com"):
            con.execute(sa.text("INSERT INTO usuarios (correo, es_admin, creado, sensor) VALUES (:c, 0, '2026-11-01', 'banda')"), {"c": correo})
        for uid, e in ((1, "a"), (3, "b"), (3, "c")):
            con.execute(sa.text("INSERT INTO suscripciones_push (usuario_id, sesion_id, endpoint, p256dh, auth, creada) VALUES (:u, 's', :e, 'p', 'a', '2026-11-01')"),
                        {"u": uid, "e": e})
        command.upgrade(cfg, "0026")
        leer = lambda: con.execute(sa.text("SELECT notificaciones FROM usuarios ORDER BY id")).scalars().all()
        assert leer() == [1, None, 1]
        columna = next(c for c in sa.inspect(con).get_columns("usuarios") if c["name"] == "notificaciones")
        assert columna["nullable"] is True
        command.downgrade(cfg, "0025")
        assert "notificaciones" not in [c["name"] for c in sa.inspect(con).get_columns("usuarios")]
        assert con.execute(sa.text("SELECT count(*) FROM suscripciones_push")).scalar() == 3
        command.upgrade(cfg, "head")
        assert leer() == [1, None, 1]
