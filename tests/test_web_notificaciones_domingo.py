"""Push «Tu semana» del domingo (`avisos.domingo`, `notificar-domingo`): a las 19:00 locales de cada quien, una vez por semana. Sin red."""
import copy
import re
from datetime import datetime, timezone

import pytest

from ayudas import listo as con_plan
from test_web_notificaciones_n4 import suscribir
from web import avisos, cli, push
from web.modelos import Ajustes, NotificacionApagada, NotificacionEnviada

TS = {"inicio": "2026-11-23", "fin": "2026-11-29", "desde": "2026-11-29T18:00", "sesiones_hechas": 3, "sesiones_total": 4,
      "km": 21.0, "minutos": 150, "corridas": 3, "destacado": {"tipo": "record", "marca": "5K"}}


def utc(d, h, m=0):
    return datetime(2026, 11, d, h, m, tzinfo=timezone.utc).replace(tzinfo=None)


@pytest.fixture
def falso(monkeypatch):
    """`calcular` falso: devuelve `tu_semana` y anota con qué se le llamó (debe traer `viaje=True`)."""
    llamadas = []

    def calcular(db, u, ahora_utc=None, *a, **kw):
        llamadas.append(kw)
        return {"hoy": {"tu_semana": TS}}
    monkeypatch.setattr("web.calculo.calcular", calcular)
    return llamadas


@pytest.fixture
def textos(monkeypatch):
    vistos = []
    real = push.armar_payload
    monkeypatch.setattr(push, "armar_payload", lambda t, c, u, g: (vistos.append((t, c, u, g)), real(t, c, u, g))[1])
    return vistos


def correr(ctx, ahora, **kw):
    with ctx.sesiones() as db:
        return avisos.domingo(db, ctx.settings, ahora, mandar=ctx.app.state.mandar_push, **kw)


def zona(ctx, uid, tz):
    with ctx.sesiones() as db:
        aj = db.get(Ajustes, uid)
        c = copy.deepcopy(aj.config)
        c["perfil"]["zona_horaria"] = tz
        aj.config = c
        db.commit()


def test_domingo_1930_local_manda_con_texto_url_y_viaje_pedido(ctx, falso, textos):
    uid, _ = con_plan(ctx)
    suscribir(ctx, uid)
    c = correr(ctx, utc(30, 1, 30))   # domingo 19:30 en Mérida (UTC-6)
    assert c == {"revisadas": 1, "fuera_de_hora": 0, "avisadas": 1, "errores": 0} and len(ctx.push_enviados) == 1
    assert falso == [{"viaje": True}]
    t = textos[-1]
    assert t[0] == "Tu semana" and t[1] == "3 de 4 sesiones · 21.0 km · Nuevo récord: 5K" and t[2] == "/#hoy" and t[3] == "domingo"


def test_17_00_sabado_y_lunes_no_mandan_ni_calculan(ctx, falso):
    uid, _ = con_plan(ctx)
    suscribir(ctx, uid)
    for cuando in (utc(29, 23), utc(29, 1, 30), utc(30, 7)):   # dom 17:00, sáb 19:30, lun 01:00 locales
        c = correr(ctx, cuando)
        assert c["fuera_de_hora"] == 1 and c["avisadas"] == 0
    assert falso == [] and ctx.push_enviados == []


def test_la_hora_siguiente_no_repite(ctx, falso):
    uid, _ = con_plan(ctx)
    suscribir(ctx, uid)
    assert correr(ctx, utc(30, 1, 5))["avisadas"] == 1
    assert correr(ctx, utc(30, 2, 5))["avisadas"] == 0
    assert len(ctx.push_enviados) == 1
    with ctx.sesiones() as db:
        assert db.query(NotificacionEnviada).filter(NotificacionEnviada.clave == "domingo:2026-11-23").count() == 1


def test_tipo_apagado_ni_se_revisa(ctx, falso):
    uid, _ = con_plan(ctx)
    suscribir(ctx, uid)
    with ctx.sesiones() as db:
        db.add(NotificacionApagada(usuario_id=uid, tipo="domingo"))
        db.commit()
    assert correr(ctx, utc(30, 1, 30)) == {"revisadas": 0, "fuera_de_hora": 0, "avisadas": 0, "errores": 0}
    assert falso == [] and ctx.push_enviados == []


def test_ensayo_no_manda_ni_guarda(ctx, falso):
    uid, _ = con_plan(ctx)
    suscribir(ctx, uid)
    c = correr(ctx, utc(30, 1, 30), ensayo=True)
    assert c["revisadas"] == 1 and c["avisadas"] == 0 and ctx.push_enviados == []
    with ctx.sesiones() as db:
        assert db.query(NotificacionEnviada).count() == 0


def test_sin_tu_semana_no_manda(ctx, monkeypatch):
    uid, _ = con_plan(ctx)
    suscribir(ctx, uid)
    monkeypatch.setattr("web.calculo.calcular", lambda db, u, ahora_utc=None, **kw: {"hoy": {}})
    assert correr(ctx, utc(30, 1, 30))["avisadas"] == 0 and ctx.push_enviados == []


def test_la_zona_horaria_decide_la_hora_local(ctx, falso):
    uid, _ = con_plan(ctx)
    suscribir(ctx, uid)
    zona(ctx, uid, "Europe/Madrid")   # UTC+1 en noviembre
    assert correr(ctx, utc(29, 17, 30))["fuera_de_hora"] == 1    # 18:30 en Madrid: aún no
    assert correr(ctx, utc(29, 18, 30))["avisadas"] == 1         # 19:30 en Madrid (en Mérida serían las 12:30)
    uid2, _ = con_plan(ctx, "b@x.com")
    suscribir(ctx, uid2, "t")
    assert correr(ctx, utc(29, 18, 40))["fuera_de_hora"] == 1    # la de Mérida sigue sin tocar; la de Madrid ya recibió


def test_un_error_no_detiene_a_los_demas(ctx, monkeypatch):
    uid, _ = con_plan(ctx)
    uid2, _ = con_plan(ctx, "b@x.com")
    suscribir(ctx, uid)
    suscribir(ctx, uid2, "t")

    def calcular(db, u, ahora_utc=None, **kw):
        if u.id == uid:
            raise RuntimeError("privado@x.com")
        return {"hoy": {"tu_semana": TS}}
    monkeypatch.setattr("web.calculo.calcular", calcular)
    c = correr(ctx, utc(30, 1, 30))
    assert c["errores"] == 1 and c["avisadas"] == 1


# --- texto (puro) ---

def test_texto_sin_plan_con_corridas_viaje_y_completa():
    ts = {"inicio": "2026-11-23", "sesiones_total": None, "corridas": 2, "km": 8.5, "viaje": {"km": 18.2, "lugar": "Lugo"}, "destacado": {"tipo": "completa"}}
    assert avisos.texto_domingo(ts, "es") == ("Tu semana", "2 corridas · 8.5 km · 18.2 km más rumbo a Lugo · ¡Semana completa!")
    assert avisos.texto_domingo({**ts, "corridas": 1, "viaje": None, "destacado": None}, "es")[1] == "1 corrida · 8.5 km"
    assert avisos.texto_domingo({**ts, "corridas": 1, "viaje": None, "destacado": None}, "en") == ("Your week", "1 run · 8.5 km")
    espera = avisos.texto_domingo({**ts, "corridas": 1, "viaje": None, "destacado": None, "viaje_espera": True}, "es")[1]
    assert espera == "1 corrida · 8.5 km · Tu viaje espera: elige el siguiente"   # arrived and waiting for a choice


def test_texto_con_plan_y_corrida_mas_larga():
    ts = {**TS, "destacado": {"tipo": "larga", "km": 12.0}, "viaje": {"km": 5.0, "lugar": "Salas"}}
    assert avisos.texto_domingo(ts, "es")[1] == "3 de 4 sesiones · 21.0 km · 5.0 km más rumbo a Salas · Tu corrida más larga: 12.0 km"


def test_el_tipo_esta_en_los_interruptores():
    assert "domingo" in push.TIPOS


def test_comando_imprime_solo_cuentas(ctx, capsys, falso):
    uid, _ = con_plan(ctx, "privado@x.com")
    suscribir(ctx, uid)
    assert cli.main(["notificar-domingo", "--ensayo"], settings=ctx.settings, motor=ctx.motor) == 0
    out = capsys.readouterr().out.strip()
    assert re.fullmatch(r"Ensayo: revisadas=1, fuera_de_hora=\d, avisadas=0, errores=0", out) and "privado" not in out


def test_el_domingo_la_tarjeta_reemplaza_a_semana_pasada():
    """`slotSemanaPasada` (site/app.js): con «Tu semana» a la vista sale sola; antes de las 18:00 sigue la de semana pasada."""
    js = open("site/app.js").read()
    assert "return ts ? [ts] : [resumenSemanaPasada(d)];" in js


def test_texto_de_caminante_sin_plan_cuenta_dias_km_y_viaje():
    ts = {"sesiones_total": None, "sesiones_hechas": None, "corridas": 0, "dias_activos": 4, "km": 12.6, "carrera": None,
          "destacado": None, "viaje": {"km": 12.6, "lugar": "Izamal"}}
    assert avisos.texto_domingo(ts, "es") == ("Tu semana", "4 días · 12.6 km esta semana · 12.6 km más rumbo a Izamal")
    assert avisos.texto_domingo({**ts, "dias_activos": 1, "viaje": None}, "es")[1] == "1 día · 12.6 km esta semana"
    assert avisos.texto_domingo({**ts, "viaje": None}, "en")[1] == "4 days · 12.6 km this week"


def test_texto_abre_con_la_carrera_de_la_semana():
    ts = {"sesiones_total": 2, "sesiones_hechas": 2, "corridas": 3, "km": 41.3, "destacado": {"tipo": "larga", "km": 10.7},
          "carrera": {"marca": "10K", "distancia_km": 10.0, "tiempo_s": 3480, "tiempo": "58:00"}}
    assert avisos.texto_domingo(ts, "es")[1] == "Corriste tu 10K en 58:00 · 2 de 2 sesiones · 41.3 km · Tu corrida más larga: 10.7 km"
    sin_marca = {**ts, "carrera": {"marca": None, "distancia_km": 12.34, "tiempo_s": 4000, "tiempo": "1:06:40"}}
    assert avisos.texto_domingo(sin_marca, "es")[1].startswith("Corriste una carrera de 12.3 km en 1:06:40 · ")


def test_texto_domingo_walk_comes_apart_from_the_runs_km():
    """Sim6 B2 #2: «5 corridas · 44 km · + 1 caminata · 3 km», never 47 km under «5 corridas»."""
    ts = {**TS, "sesiones_total": None, "corridas": 5, "km": 44.0, "caminatas": 1, "km_caminatas": 3.0}
    titulo, cuerpo = avisos.texto_domingo(ts, "es")
    assert "5 corridas · 44.0 km · + 1 caminata · 3.0 km" in cuerpo
