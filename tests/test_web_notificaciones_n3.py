"""N3: «ya llegó tu corrida» tras la subida del tubo. Sin red: `ctx.push_enviados`."""
import os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
from cryptography.hazmat.primitives.asymmetric import ec

from ayudas import HOY, listo as persona_con_plan, paquete_chico, subir, token_tubo as token, usuario_amigo
from web import avisos, calculo, push
from web.modelos import NotificacionApagada, NotificacionEnviada, Plan, Sesion, Sincronizacion, Subida, SuscripcionPush, Usuario, ahora


@pytest.fixture
def textos(monkeypatch):
    vistos = []
    real = push.armar_payload
    monkeypatch.setattr(push, "armar_payload", lambda t, c, u, g: (vistos.append((t, c, u, g)), real(t, c, u, g))[1])
    return vistos


def hoy():
    return datetime.now(timezone.utc).astimezone(ZoneInfo("America/Merida")).date()   # el «hoy» de la app (zona por defecto), a cualquier hora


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
        db.get(Usuario, uid).notificaciones = True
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
        db.get(Usuario, uid).notificaciones = True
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


# --- R5: «sesión cumplida» ---

DIA = HOY.date()   # miércoles de la semana 3 del plan de `ayudas.listo`


def con_plan_y_tubo(ctx):
    """Persona con plan, repo vinculado, una subida buena previa y un dispositivo suscrito."""
    uid, _ = persona_con_plan(ctx)
    with ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        u.repo_id, u.repo, u.notificaciones = 777, "amigo/garmin-prueba", True
        k = ec.generate_private_key(ec.SECP256R1())
        db.add(Subida(usuario_id=uid, ok=True, bytes=1))
        db.add(Sesion(id="s" * 64, usuario_id=uid, expira=ahora() + timedelta(days=5)))
        db.add(SuscripcionPush(usuario_id=uid, sesion_id="s" * 64, endpoint="https://fcm.googleapis.com/fcm/send/z",
                               p256dh=push.b64(push._punto(k.public_key())), auth=push.b64(os.urandom(16))))
        db.commit()
        sesiones = next(w for w in db.get(Plan, uid).plan["weeks"] if w["n"] == 3)["sessions"]
    return uid, ctx.cliente(), max(s["minutes"] for s in sesiones)


def corrida_de(minutos, ident="n1", km=5200.0):
    return {**act(ident, DIA, km=km), "duration": minutos * 60.0}


def test_una_corrida_que_completa_una_sesion_lo_dice(ctx, textos):
    uid, cl, minutos = con_plan_y_tubo(ctx)
    r = subir(cl, token(ctx), paquete(corrida_de(minutos)))
    assert r.status_code == 200 and r.json() == {"ok": True}
    assert textos[-1][1] == "Ya llegó tu corrida: 5.2 km, sesión cumplida" and len(ctx.push_enviados) == 1
    assert "n1" not in textos[-1][1]


def test_sesion_cumplida_en_ingles_y_sin_distancia(ctx, textos):
    uid, cl, minutos = con_plan_y_tubo(ctx)
    with ctx.sesiones() as db:
        db.get(Usuario, uid).idioma = "en"
        db.commit()
    subir(cl, token(ctx), paquete(corrida_de(minutos, km=0)))
    assert textos[-1][1] == "Your run is in: session complete"


def test_corrida_corta_avisa_como_siempre(ctx, textos):
    _, cl, _ = con_plan_y_tubo(ctx)
    subir(cl, token(ctx), paquete(corrida_de(3)))
    assert textos[-1][1] == "Ya llegó tu corrida: 5.2 km"


def test_varias_no_dicen_sesion(ctx, textos):
    _, cl, minutos = con_plan_y_tubo(ctx)
    subir(cl, token(ctx), paquete(corrida_de(minutos), corrida_de(minutos, "n2", km=6000.0)))
    assert textos[-1][1] == "Llegaron 2 corridas nuevas."


@pytest.mark.parametrize("falla", ["calculo", "regla"])
def test_si_el_calculo_truena_sale_el_aviso_simple(ctx, textos, monkeypatch, falla):
    _, cl, minutos = con_plan_y_tubo(ctx)
    if falla == "calculo":
        monkeypatch.setattr(calculo, "calcular_base", lambda *a, **k: (_ for _ in ()).throw(calculo.DataInvalido(["x"])))
    else:
        monkeypatch.setattr(avisos, "cumple_sesion", lambda *a: 1 / 0)
    r = subir(cl, token(ctx), paquete(corrida_de(minutos)))
    assert r.status_code == 200 and r.json() == {"ok": True}
    assert textos[-1][1] == "Ya llegó tu corrida: 5.2 km" and len(ctx.push_enviados) == 1


def test_sin_quien_reciba_no_se_calcula(ctx, monkeypatch):
    uid, cl, minutos = con_plan_y_tubo(ctx)
    with ctx.sesiones() as db:
        db.get(Usuario, uid).notificaciones = False
        db.commit()
    llamadas = []
    monkeypatch.setattr(calculo, "calcular_base", lambda *a, **k: llamadas.append(1))
    assert subir(cl, token(ctx), paquete(corrida_de(minutos))).status_code == 200
    assert llamadas == [] and ctx.push_enviados == []


def _data(*acts_dia):
    return {"semanas_hoy": [{"dias": [{"fecha": DIA.isoformat(), "actividades": list(acts_dia)}]}]}


def _fila(minutos=30, km=5.2, estado="hecha", cat="run"):
    return {"cat": cat, "minutos": minutos, "km": km, "sesion": {"nombre": "x", "estado": estado} if estado else None}


@pytest.mark.parametrize("data, si", [
    (_data(_fila()), True),
    (_data(_fila(), _fila(minutos=45, km=8.0), _fila(cat="fuerza", estado=None)), True),
    (_data(_fila(), _fila(minutos=20, km=3.0, estado=None)), False),   # semana llena: pudo quitarle la sesión a otra corrida
    (_data(_fila(estado="incompleta")), False),
    (_data(_fila(estado=None)), False),
    (_data(_fila(), _fila(km=6.0)), False),          # dos corridas de los mismos minutos: no se sabe cuál cumplió
    (_data(_fila(km=7.0)), False),                   # no es la misma corrida
    (_data(_fila(minutos=31)), False),
    ({}, False),
])
def test_cumple_sesion_solo_con_certeza(data, si):
    corrida = {"startTimeLocal": f"{DIA.isoformat()} 07:00:00", "duration": 1800.0, "distance": 5200.0}
    assert avisos.cumple_sesion(data, corrida) is si


# --- sincronización a mano: la corrida llega al grupo aunque no haya push personal ---

def con_grupo(ctx, uid):
    """Un grupo con la persona y una amiga suscrita; devuelve (grupo_id, id de la amiga)."""
    from web.modelos import Grupo, MiembroGrupo
    k = ec.generate_private_key(ec.SECP256R1())
    with ctx.sesiones() as db:
        b = Usuario(correo="beta@x.com", nombre="Beta", notificaciones=True)
        g = Grupo(nombre="Los Fieras")
        db.add_all([b, g])
        db.flush()
        db.add_all([MiembroGrupo(grupo_id=g.id, usuario_id=uid), MiembroGrupo(grupo_id=g.id, usuario_id=b.id),
                    Sesion(id="b" * 64, usuario_id=b.id, expira=ahora() + timedelta(days=5))])
        db.flush()
        db.add(SuscripcionPush(usuario_id=b.id, sesion_id="b" * 64, endpoint="https://fcm.googleapis.com/fcm/send/b",
                               p256dh=push.b64(push._punto(k.public_key())), auth=push.b64(os.urandom(16))))
        db.commit()
        return g.id, b.id


def autos(ctx, gid):
    from web.modelos import ChatMensaje
    with ctx.sesiones() as db:
        return [m.dato for m in db.query(ChatMensaje).filter_by(grupo_id=gid, tipo="auto")]


def destinos(ctx):
    return sorted(e.endpoint[-1] for e in ctx.push_enviados)


def test_sync_a_mano_avisa_al_grupo_pero_no_a_uno_mismo(ctx):
    uid, cl = listo(ctx)
    gid, _ = con_grupo(ctx, uid)
    with ctx.sesiones() as db:
        db.add(Sincronizacion(usuario_id=uid, tipo="normal", estado="esperando"))
        db.commit()
    subir(cl, token(ctx), paquete(act("n1", hoy())))
    assert [a["tipo"] for a in autos(ctx, gid)] == ["corrida"]   # el chat sí
    assert destinos(ctx) == ["b"]   # push al grupo (a la amiga), no el personal «ya llegó tu corrida»
    subir(cl, token(ctx), paquete(act("n1", hoy())))   # misma actividad otra vez: nada nuevo
    assert len(autos(ctx, gid)) == 1 and destinos(ctx) == ["b"]


def test_programada_avisa_a_uno_mismo_y_al_grupo(ctx):
    uid, cl = listo(ctx)
    gid, _ = con_grupo(ctx, uid)
    subir(cl, token(ctx), paquete(act("n1", hoy())))
    assert len(autos(ctx, gid)) == 1 and destinos(ctx) == sorted(["b", "z"])


def test_primera_subida_no_llena_el_chat(ctx):
    uid = usuario_amigo(ctx, repo_id=777)
    gid, _ = con_grupo(ctx, uid)
    assert subir(ctx.cliente(), token(ctx), paquete(act("n1", hoy()))).status_code == 200
    assert autos(ctx, gid) == [] and ctx.push_enviados == []
