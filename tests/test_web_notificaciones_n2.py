"""N2: avisos de Juntos (reacciones y comentarios) y de cambios del coach o de la IA. Sin red: `ctx.push_enviados`."""
import json
import os
from datetime import timedelta

import pytest

from ayudas import (act, csrf_de, dar, falso_calcular, ids_feed, listo, liga, llamar, post_grupos, sesion_grupos, token_para, tres,
                    uid_de)
from web import feed, push
from web.modelos import Cambio, MiembroGrupo, NotificacionApagada, NotificacionEnviada, Usuario, ahora
from cryptography.hazmat.primitives.asymmetric import ec

import test_web_comentarios as tc
from test_web_feed import reaccionar


def endpoint(n):
    return f"https://fcm.googleapis.com/fcm/send/{n}"


def suscribir(cl, n):
    k = ec.generate_private_key(ec.SECP256R1())
    r = cl.post("/notificaciones/suscribir", data={"endpoint": endpoint(n), "p256dh": push.b64(push._punto(k.public_key())),
                                                   "auth": push.b64(os.urandom(16)), "csrf": csrf_de(cl.get("/notificaciones").text)})
    assert r.status_code == 200


@pytest.fixture
def textos(monkeypatch):
    """Lo que armaría el push: (titulo, cuerpo, url, tag) por aviso."""
    vistos = []
    real = push.armar_payload

    def f(t, c, u, g):
        vistos.append((t, c, u, g))
        return real(t, c, u, g)
    monkeypatch.setattr(push, "armar_payload", f)
    return vistos


def destinos(ctx):
    return [e.endpoint.rsplit("/", 1)[1] for e in ctx.push_enviados]


def nombrar(ctx, **nombres):
    with ctx.sesiones() as db:
        for k, n in nombres.items():
            u = db.get(Usuario, uid_de(ctx, f"{k}@x.com"))
            u.nombre, u.apellido = n, ""
        db.commit()


def escena(web_ctx, monkeypatch):
    a, b, c, gid = tres(web_ctx)
    ua, ub = uid_de(web_ctx, "a@x.com"), uid_de(web_ctx, "b@x.com")
    nombrar(web_ctx, a="Ana", b="Beto")
    monkeypatch.setattr(feed.calculo, "calcular_base", falso_calcular({ua: [(1, act())], ub: [(2, act())]}))
    for cl, n in ((a, "a"), (b, "b")):
        suscribir(cl, n)
    clave = next(x["clave"] for x in ids_feed(a)["items"] if x["usuario_id"] == ua)
    return a, b, c, gid, ua, ub, clave


# --- reacciones ---

def test_reaccion_avisa_al_dueno_una_vez_sin_nombre_de_actividad(web_ctx, monkeypatch, textos):
    a, b, c, gid, ua, ub, clave = escena(web_ctx, monkeypatch)
    assert reaccionar(b, ua, clave).status_code == 200
    assert destinos(web_ctx) == ["a"]
    assert textos[-1][1] == "Beto reaccionó a tu actividad." and textos[-1][2] == "/#juntos"
    assert reaccionar(b, ua, clave).status_code == 200            # quitar: no avisa
    assert reaccionar(b, ua, clave, "👏").status_code == 200      # otra vez nueva (otro emoji): misma persona + actividad, no repite
    assert destinos(web_ctx) == ["a"]
    with web_ctx.sesiones() as db:
        assert db.query(NotificacionEnviada).filter_by(usuario_id=ua).one().clave == f"reac:{ub}:{clave}"


def test_reaccion_a_lo_propio_no_avisa_y_el_interruptor_la_calla(web_ctx, monkeypatch):
    a, b, c, gid, ua, ub, clave = escena(web_ctx, monkeypatch)
    assert reaccionar(a, ua, clave).status_code == 200
    assert web_ctx.push_enviados == []
    with web_ctx.sesiones() as db:
        db.add(NotificacionApagada(usuario_id=ua, tipo="social"))
        db.commit()
    reaccionar(b, ua, clave)
    assert web_ctx.push_enviados == []


def test_aviso_en_el_idioma_de_quien_recibe(web_ctx, monkeypatch, textos):
    a, b, c, gid, ua, ub, clave = escena(web_ctx, monkeypatch)
    with web_ctx.sesiones() as db:
        db.get(Usuario, ua).idioma = "en"
        db.commit()
    reaccionar(b, ua, clave)
    assert textos[-1][1] == "Beto reacted to your activity."


def test_fallo_del_envio_no_rompe_la_reaccion_ni_el_comentario(web_ctx, monkeypatch):
    a, b, c, gid, ua, ub, clave = escena(web_ctx, monkeypatch)

    def malo(envios):
        raise RuntimeError("red caída")
    web_ctx.app.state.mandar_push = malo
    r = reaccionar(b, ua, clave)
    assert r.status_code == 200 and r.json()["reacciones"]["🔥"]["n"] == 1
    r = tc.comentar(b, ua, clave)
    assert r.status_code == 200 and r.json()["n"] == 1


# --- comentarios ---

def test_comentario_avisa_a_dueno_y_comentaristas_en_un_solo_lote_sin_el_texto(web_ctx, monkeypatch, textos):
    a, b, c, gid, ua, ub, clave = escena(web_ctx, monkeypatch)
    d = sesion_grupos(web_ctx, "d@x.com")
    post_grupos(d, f"/grupos/unirse/{liga(a, gid)}")
    nombrar(web_ctx, d="Dani")
    suscribir(d, "d")
    lotes = []
    base = web_ctx.app.state.mandar_push
    web_ctx.app.state.mandar_push = lambda envios: (lotes.append(len(envios)), base(envios))[1]
    assert tc.comentar(b, ua, clave, "SECRETO-TEXTO").status_code == 200
    assert destinos(web_ctx) == ["a"] and textos[-1][1] == "Beto comentó tu actividad."
    web_ctx.push_enviados.clear()
    lotes.clear()
    assert tc.comentar(d, ua, clave, "SECRETO-DOS").status_code == 200
    assert sorted(destinos(web_ctx)) == ["a", "b"] and lotes == [2]          # un solo lote
    cuerpos = sorted(t[1] for t in textos[-2:])
    assert cuerpos == ["Dani comentó tu actividad.", "Dani también comentó una actividad que comentaste."]
    assert not any("SECRETO" in x for t in textos for x in t)
    web_ctx.push_enviados.clear()
    assert tc.comentar(a, ua, clave, "gracias").status_code == 200           # la dueña: avisa a quienes comentaron, no a ella
    assert sorted(destinos(web_ctx)) == ["b", "d"]


def test_comentario_no_avisa_a_quien_ya_no_ve_la_actividad(web_ctx, monkeypatch):
    a, b, c, gid, ua, ub, clave = escena(web_ctx, monkeypatch)
    d = sesion_grupos(web_ctx, "d@x.com")
    post_grupos(d, f"/grupos/unirse/{liga(a, gid)}")
    tc.comentar(b, ua, clave)
    web_ctx.push_enviados.clear()
    with web_ctx.sesiones() as db:   # b sale del grupo: ya no ve a Ana
        db.query(MiembroGrupo).filter_by(usuario_id=ub).delete()
        db.commit()
    tc.comentar(d, ua, clave)
    assert destinos(web_ctx) == ["a"]


def test_comentario_respeta_el_interruptor(web_ctx, monkeypatch):
    a, b, c, gid, ua, ub, clave = escena(web_ctx, monkeypatch)
    with web_ctx.sesiones() as db:
        db.add(NotificacionApagada(usuario_id=ua, tipo="social"))
        db.commit()
    tc.comentar(b, ua, clave)
    assert web_ctx.push_enviados == []


# --- poda ---

def test_poda_de_claves_viejas_al_insertar(web_ctx, monkeypatch):
    a, b, c, gid, ua, ub, clave = escena(web_ctx, monkeypatch)
    with web_ctx.sesiones() as db:
        db.add(NotificacionEnviada(usuario_id=ua, clave="vieja", fecha=ahora() - timedelta(days=61)))
        db.add(NotificacionEnviada(usuario_id=ua, clave="reciente", fecha=ahora() - timedelta(days=59)))
        db.commit()
    reaccionar(b, ua, clave)
    with web_ctx.sesiones() as db:
        assert {k for (k,) in db.query(NotificacionEnviada.clave)} == {"reciente", f"reac:{ub}:{clave}"}


# --- cambios del coach ---

def par(web_ctx, monkeypatch=None):
    uid_a, atleta = listo(web_ctx, "atleta@x.com")
    uid_c, coach = listo(web_ctx, "coach@x.com", con_plan=False)
    with web_ctx.sesiones() as db:
        db.get(Usuario, uid_c).apodo = "Lalo"
        db.commit()
    dar(atleta, "coach@x.com")
    suscribir(atleta, "atleta")
    suscribir(coach, "coach")
    return uid_a, atleta, uid_c, coach


def viaje(cl, quien, desde="2027-03-01"):
    pref = f"/a/{quien}" if quien else ""
    r = cl.get(f"{pref}/plan/acciones")
    return cl.post(f"{pref}/plan/viaje", data={"csrf": csrf_de(r.text), "desde": desde, "hasta": desde[:-2] + "05"})


def test_cambio_del_coach_avisa_al_atleta_y_no_al_coach_ni_el_propio(web_ctx, textos):
    ua, atleta, uc, coach = par(web_ctx)
    viaje(atleta, None)                                   # el propio cambio: nada
    assert web_ctx.push_enviados == []
    viaje(coach, ua)
    assert destinos(web_ctx) == ["atleta"]
    t, c, u, tag = textos[-1]
    assert c == "Tu coach Lalo ajustó tu plan." and u.startswith("/historial#c") and tag == "coach"
    with web_ctx.sesiones() as db:
        assert Cambio.__name__ and db.query(Cambio).filter_by(via="coach").count() == 1


def test_diez_minutos_entre_avisos_y_deshacer_por_el_coach_cuenta(web_ctx):
    ua, atleta, uc, coach = par(web_ctx)
    viaje(coach, ua, "2027-03-01")
    viaje(coach, ua, "2027-04-01")                        # dentro de los 10 min: no
    assert len(web_ctx.push_enviados) == 1
    with web_ctx.sesiones() as db:
        db.query(NotificacionEnviada).update({"fecha": ahora() - timedelta(minutes=11)})
        cid = db.query(Cambio).filter_by(via="coach").order_by(Cambio.id.desc()).first().id
        db.commit()
    r = coach.get(f"/a/{ua}/historial")
    r = coach.post(f"/a/{ua}/historial/{cid}/deshacer", data={"csrf": csrf_de(r.text)})
    assert r.status_code in (200, 303)
    with web_ctx.sesiones() as db:
        assert db.query(Cambio).filter(Cambio.descripcion.like("Deshacer:%")).count() == 1
    assert len(web_ctx.push_enviados) == 2


def test_interruptor_coach_apagado_calla_el_aviso(web_ctx):
    ua, atleta, uc, coach = par(web_ctx)
    with web_ctx.sesiones() as db:
        db.add(NotificacionApagada(usuario_id=ua, tipo="coach"))
        db.commit()
    viaje(coach, ua)
    assert web_ctx.push_enviados == []


def test_mcp_del_coach_avisa_y_la_propia_ia_dice_tu_ia(web_ctx, textos):
    ua, atleta, uc, coach = par(web_ctx)
    with web_ctx.cliente() as cl:
        err, txt = llamar(cl, token_para(web_ctx, uc), "agregar_carrera", fecha="2027-02-01", atleta=ua)
        assert not err, txt
        assert destinos(web_ctx) == ["atleta"] and textos[-1][1] == "La IA de Lalo ajustó tu plan."
        with web_ctx.sesiones() as db:
            db.query(NotificacionEnviada).update({"fecha": ahora() - timedelta(minutes=11)})
            db.commit()
        web_ctx.push_enviados.clear()
        err, txt = llamar(cl, token_para(web_ctx, ua), "agregar_carrera", fecha="2027-03-01")
        assert not err, txt
        assert destinos(web_ctx) == ["atleta"] and textos[-1][1] == "Tu IA ajustó tu plan."
        web_ctx.push_enviados.clear()
        err, txt = llamar(cl, token_para(web_ctx, uc), "deshacer", cambio_id=json.loads(txt)["cambio_id"])   # el coach no puede: error y sin aviso
    assert web_ctx.push_enviados == []


def test_fallo_del_envio_no_rompe_el_cambio_del_coach(web_ctx):
    ua, atleta, uc, coach = par(web_ctx)

    def malo(envios):
        raise RuntimeError("red caída")
    web_ctx.app.state.mandar_push = malo
    r = viaje(coach, ua)
    assert r.status_code in (200, 303)
    with web_ctx.sesiones() as db:
        assert db.query(Cambio).filter_by(via="coach").count() == 1
