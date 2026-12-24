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


# --- Thursday slot for people without a plan: one gentle nudge when the next stop is close ---

def _caminante(ctx, km_hoy):
    """No-plan walker with a personal trip on «progreso» who walked `km_hoy` on the trip's first day (Wednesday 2026-11-25)."""
    from test_web_notificaciones_n4 import suscribir
    from test_web_viaje_hoy import garmin, token
    uid, cl = con_plan(ctx, con_plan=False)
    with ctx.sesiones() as db:
        db.get(Usuario, uid).sin_plan = True
        db.commit()
    suscribir(ctx, uid)
    assert cl.post("/api/viaje/elegir", data={"csrf": token(cl), "pais": "yucatan", "ruta": "progreso"}).status_code == 200
    garmin(ctx, uid, "w", "2026-11-25", km_hoy, "walking")
    return uid


def _jueves(ctx, **kw):
    from ayudas import HOY
    with ctx.sesiones() as db:
        return avisos.semana(db, ctx.settings, HOY.replace(tzinfo=None), mandar=ctx.app.state.mandar_push, **kw)


def test_sin_plan_con_parada_cercana_recibe_un_aviso_amable(ctx, monkeypatch):
    vistos = []
    from web import push
    real = push.armar_payload
    monkeypatch.setattr(push, "armar_payload", lambda t, c, u, g: (vistos.append((t, c, u, g)), real(t, c, u, g))[1])
    _caminante(ctx, 12.0)   # next stop (Dzibilchaltún, km 15 of 30) is 3.0 km away
    assert _jueves(ctx)["avisadas"] == 1
    assert vistos[-1][1] == "Te faltan 3.0 km para Dzibilchaltún." and vistos[-1][3] == "semana"
    assert _jueves(ctx)["avisadas"] == 0   # once per week


def test_sin_plan_con_parada_lejos_no_recibe_nada(ctx):
    _caminante(ctx, 4.0)   # 13 km to go, far above 2x the daily average and above 5 km
    assert _jueves(ctx)["avisadas"] == 0 and ctx.push_enviados == []


def test_sin_plan_ni_viaje_no_recibe_nada(ctx):
    from test_web_notificaciones_n4 import suscribir
    uid, _ = con_plan(ctx, con_plan=False)
    with ctx.sesiones() as db:
        db.get(Usuario, uid).sin_plan = True
        db.commit()
    suscribir(ctx, uid)
    assert _jueves(ctx)["avisadas"] == 0 and ctx.push_enviados == []
