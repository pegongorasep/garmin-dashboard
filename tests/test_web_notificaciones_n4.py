"""N4: aviso semanal «te faltan sesiones» y el comando `notificar-semana`. Sin red: `ctx.push_enviados`."""
import os
from datetime import timedelta

import pytest
import yaml
from cryptography.hazmat.primitives.asymmetric import ec

from ayudas import HOY, listo as con_plan
from web import avisos, cli, push
from web.modelos import NotificacionApagada, NotificacionEnviada, Sesion, SuscripcionPush, Usuario, ahora


def suscribir(ctx, uid, sid="s"):
    k = ec.generate_private_key(ec.SECP256R1())
    with ctx.sesiones() as db:
        db.get(Usuario, uid).notificaciones = True
        db.add(Sesion(id=sid * 64, usuario_id=uid, expira=ahora() + timedelta(days=5)))
        db.add(SuscripcionPush(usuario_id=uid, sesion_id=sid * 64, endpoint=f"https://fcm.googleapis.com/fcm/send/{sid}",
                               p256dh=push.b64(push._punto(k.public_key())), auth=push.b64(os.urandom(16))))
        db.commit()


def correr(ctx, **kw):
    with ctx.sesiones() as db:
        return avisos.semana(db, ctx.settings, HOY.replace(tzinfo=None), mandar=ctx.app.state.mandar_push, **kw)


@pytest.fixture
def textos(monkeypatch):
    vistos = []
    real = push.armar_payload
    monkeypatch.setattr(push, "armar_payload", lambda t, c, u, g: (vistos.append((t, c, u, g)), real(t, c, u, g))[1])
    return vistos


def semana_falsa(pendientes=2, **extra):
    ses = [{"estado": "pendiente"}] * pendientes + [{"estado": "hecha"}]
    d = {"hoy": {"tarjeta": {"tipo": "hoy"}}, "semana_hoy_idx": 0,
         "semanas_hoy": [{"n": 3, "inicio": "2026-11-23", "estado": "actual", "plan": {"total": 3}, "sesiones": ses}],
         "plan": {"semanas": [{"n": 3}]}}
    d.update(extra)
    return d


# --- reglas puras ---

def test_pendientes_cuenta_y_da_el_lunes():
    assert avisos.pendientes_semana(semana_falsa(2)) == ("2026-11-23", 2)


@pytest.mark.parametrize("cambio", [
    {"hoy": {"tarjeta": {"tipo": "pausa"}}}, {"hoy": {"tarjeta": {"tipo": "plan_terminado"}}}, {"hoy": {"tarjeta": {"tipo": "sin_plan"}}},
    {"plan": {"semanas": [{"n": 3, "marca": "enfermedad"}]}}, {"plan": {"semanas": [{"n": 3, "marca": "viaje"}]}},
    {"plan": {"semanas": [{"n": 3, "marca": "carrera", "marcas": ["carrera", "viaje"]}]}},
])
def test_no_avisa_si(cambio):
    assert avisos.pendientes_semana(semana_falsa(2, **cambio)) is None


def test_no_avisa_sin_pendientes_ni_plan():
    assert avisos.pendientes_semana(semana_falsa(0)) is None
    d = semana_falsa(2)
    d["semanas_hoy"][0]["plan"] = None
    assert avisos.pendientes_semana(d) is None
    assert avisos.pendientes_semana({}) is None


def test_una_marca_de_carrera_si_avisa():
    assert avisos.pendientes_semana(semana_falsa(1, plan={"semanas": [{"n": 3, "marca": "carrera"}]})) == ("2026-11-23", 1)


# --- con base ---

def test_avisa_con_plan_en_curso_texto_url_y_una_sola_vez(ctx, textos):
    uid, _ = con_plan(ctx)
    suscribir(ctx, uid)
    c = correr(ctx)
    assert c["avisadas"] == 1 and c["errores"] == 0 and len(ctx.push_enviados) == 1
    t = textos[-1]
    assert t[1].startswith("Te faltan ") and t[1].endswith(" sesiones esta semana.") and t[2] == "/" and t[3] == "semana"
    with ctx.sesiones() as db:
        assert db.query(NotificacionEnviada).filter_by(usuario_id=uid).one().clave.startswith("semana:2026-")
    assert correr(ctx)["avisadas"] == 0 and len(ctx.push_enviados) == 1   # idempotente


def test_singular_e_ingles(ctx, textos, monkeypatch):
    uid, _ = con_plan(ctx)
    suscribir(ctx, uid)
    with ctx.sesiones() as db:
        db.get(Usuario, uid).idioma = "en"
        db.commit()
    monkeypatch.setattr("web.calculo.calcular", lambda db, u, ahora_utc=None: semana_falsa(1))
    correr(ctx)
    assert textos[-1][1] == "You have 1 session left this week."


def test_ensayo_no_manda_ni_guarda(ctx):
    uid, _ = con_plan(ctx)
    suscribir(ctx, uid)
    c = correr(ctx, ensayo=True)
    assert c == {"revisadas": 1, "con_pendientes": 1, "avisadas": 0, "errores": 0}
    assert ctx.push_enviados == []
    with ctx.sesiones() as db:
        assert db.query(NotificacionEnviada).count() == 0


def test_sin_suscripcion_apagado_o_borrado_ni_se_revisa(ctx):
    uid, _ = con_plan(ctx)
    assert correr(ctx)["revisadas"] == 0                       # sin suscripción
    suscribir(ctx, uid)
    with ctx.sesiones() as db:
        db.add(NotificacionApagada(usuario_id=uid, tipo="semana"))
        db.commit()
    assert correr(ctx)["revisadas"] == 0                       # interruptor apagado
    with ctx.sesiones() as db:
        db.query(NotificacionApagada).delete()
        db.get(Usuario, uid).borrado = ahora()
        db.commit()
    assert correr(ctx)["revisadas"] == 0                       # cuenta borrada
    assert ctx.push_enviados == []


def test_sesion_vencida_no_cuenta(ctx):
    uid, _ = con_plan(ctx)
    suscribir(ctx, uid)
    with ctx.sesiones() as db:
        db.query(Sesion).filter_by(id="s" * 64).update({"expira": ahora() - timedelta(days=1)})
        db.commit()
    assert correr(ctx)["revisadas"] == 0


def test_sin_plan_no_avisa(ctx):
    uid, _ = con_plan(ctx, con_plan=False)
    suscribir(ctx, uid)
    c = correr(ctx)
    assert c["avisadas"] == 0 and ctx.push_enviados == []


def test_un_error_no_detiene_a_los_demas(ctx, monkeypatch):
    a, _ = con_plan(ctx, "a@x.com")
    b, _ = con_plan(ctx, "b@x.com")
    suscribir(ctx, a, "a")
    suscribir(ctx, b, "b")
    real = __import__("web.calculo", fromlist=["x"]).calcular

    def calcular(db, u, *args, **kw):
        if u.id == a:
            raise ValueError("secreto@x.com")
        return real(db, u, *args, **kw)
    monkeypatch.setattr("web.calculo.calcular", calcular)
    c = correr(ctx)
    assert c["errores"] == 1 and c["avisadas"] == 1 and c["revisadas"] == 2


def test_comando_imprime_solo_cuentas(ctx, capsys, caplog):
    uid, _ = con_plan(ctx, "privado@x.com")
    suscribir(ctx, uid)
    with caplog.at_level("DEBUG"):
        assert cli.main(["notificar-semana", "--ensayo"], settings=ctx.settings, motor=ctx.motor) == 0
    sal = capsys.readouterr()
    assert sal.out.strip() == "Ensayo: revisadas=1, con_pendientes=1, avisadas=0, errores=0"
    for prohibido in ("privado", "Ana", "fcm", "@"):
        assert prohibido not in sal.out + sal.err + caplog.text
    assert ctx.push_enviados == []


def test_comando_sin_ensayo_manda(ctx, capsys):
    uid, _ = con_plan(ctx)
    suscribir(ctx, uid)
    ctx.settings.database_url = "sqlite://"
    # el reloj del comando es el real: con el plan de prueba (2026) no hay semana en curso, solo debe imprimir cuentas
    assert cli.main(["notificar-semana"], settings=ctx.settings, motor=ctx.motor) == 0
    assert capsys.readouterr().out.strip().startswith("revisadas=1")


def test_workflow_yaml_valido():
    w = yaml.safe_load(open(".github/workflows/notificar.yml"))
    assert w[True]["schedule"] == [{"cron": "0 16 * * 4"}, {"cron": "0 * * * 0"}, {"cron": "0 0-6 * * 1"}]
    assert w[True]["workflow_dispatch"]["inputs"]["ensayo"]["default"] is True
    j = w["jobs"]["notificar"]
    assert j["if"] == "github.repository == 'pegongorasep/garmin-dashboard'" and j["permissions"] == {"contents": "read", "id-token": "write"}
    paso = j["steps"][-1]
    assert "${{ github.event" not in paso["run"] and "${{" not in paso["run"] and paso["env"]["ENSAYO"]
    assert "--args=\"${ARGS}\"" in paso["run"] and "--wait" in paso["run"]
    assert "ensayo" not in w["jobs"]["notificar"]["steps"][-1]["run"].split("if [")[0]   # sin ensayo por defecto fuera del if


@pytest.mark.parametrize("preferencia", [None, False])
def test_con_las_notificaciones_sin_encender_ni_se_calcula(ctx, preferencia):
    uid, _ = con_plan(ctx)
    suscribir(ctx, uid)
    with ctx.sesiones() as db:
        db.get(Usuario, uid).notificaciones = preferencia
        db.commit()
    assert correr(ctx) == {"revisadas": 0, "con_pendientes": 0, "avisadas": 0, "errores": 0} and ctx.push_enviados == []
