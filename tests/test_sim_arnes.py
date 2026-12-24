"""The use-simulation harness (scripts/sim/): clock file, day closing with the periodic jobs, mail recorder, prize catalogue.
No Chrome here (the phone is checked only for JS syntax)."""
import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from scripts.sim import actividad, comun, dia
from web import auth, modelos
from web.modelos import Usuario

ROOT = Path(__file__).resolve().parent.parent
THURSDAY = "2026-12-31T08:00"


@pytest.fixture
def sim(tmp_path):
    """A sim run on a fresh SQLite, frozen clock at Thursday 08:00 local (Mérida)."""
    comun.iniciar_reloj(tmp_path, THURSDAY, corre=False)
    app = comun.crear_app_sim(tmp_path)
    yield app, tmp_path
    app.state.motor.dispose()
    comun.restaurar_reloj()


def test_the_clock_file_drives_the_app_clock(sim):
    app, carpeta = sim
    reloj = comun.abrir_reloj(carpeta)
    assert app.state.reloj() == datetime(2026, 12, 31, 14, 0, tzinfo=timezone.utc)   # 08:00 in Mérida (UTC-6)
    assert modelos.ahora() == datetime(2026, 12, 31, 14, 0)   # stored timestamps follow it too
    reloj.fijar(datetime.fromisoformat("2027-01-04T21:30"))
    assert app.state.reloj() == datetime(2027, 1, 5, 3, 30, tzinfo=timezone.utc)
    assert modelos.ahora() == datetime(2027, 1, 5, 3, 30)
    assert comun.describir(reloj) == "2027-01-04 21:30 (lunes) America/Merida"


def test_a_running_clock_ticks_from_its_anchor(tmp_path):
    seconds = [1000.0]
    reloj = comun.Reloj(tmp_path / "reloj.json", tiempo=lambda: seconds[0])
    reloj.fijar(datetime.fromisoformat("2026-12-28T08:00"), corre=True)
    seconds[0] += 90
    assert reloj.ahora() == datetime(2026, 12, 28, 14, 1, 30, tzinfo=timezone.utc)
    reloj.fijar(reloj.ahora() + timedelta(days=1))   # `avanzar --dias 1` re-anchors
    assert reloj.local().isoformat() == "2026-12-29T08:01:30-06:00"


def test_the_mail_recorder_captures_the_login_code(sim):
    app, carpeta = sim
    client = TestClient(app, base_url="http://127.0.0.1:8031")
    assert client.post("/api/app/codigo", json={"correo": "ana@sim.example"}).json() == {"ok": True}
    mail = comun.ultimo_correo(carpeta, "ANA@sim.example")
    assert mail is not None and mail["sim"].startswith("2026-12-31T08:00")
    assert mail["codigo"] and len(mail["codigo"]) == 6
    entered = client.post("/api/app/entrar", json={"correo": "ana@sim.example", "codigo": mail["codigo"]})
    assert entered.status_code == 200 and "sesion" in entered.json()


def test_jobs_follow_the_production_schedule():
    at = lambda text: datetime.fromisoformat(text).replace(tzinfo=timezone.utc)   # noqa: E731
    assert dia.jobs_at(at("2026-12-31T16:00")) == ["notificar-semana"]   # Thursday 16:00 UTC
    assert dia.jobs_at(at("2026-12-31T10:00")) == ["limpiar-cuentas"]
    assert dia.jobs_at(at("2027-01-03T19:00")) == ["notificar-domingo"]   # every hour of Sunday
    assert dia.jobs_at(at("2027-01-04T03:00")) == ["notificar-domingo"]   # Monday small hours
    assert dia.jobs_at(at("2027-01-04T07:00")) == []
    assert dia.jobs_at(at("2026-12-30T12:00")) == []


def test_close_day_moves_the_date_and_runs_the_jobs(sim):
    app, carpeta = sim
    with app.state.sesiones() as db:   # an account that never signed in is older than 24 h by the time the day closes
        db.add(Usuario(correo="fantasma@sim.example", creado=datetime(2026, 12, 29, 12, 0)))
        db.commit()
    log = dia.cerrar_dia(carpeta)
    reloj = comun.abrir_reloj(carpeta)
    assert reloj.local().isoformat() == "2027-01-01T07:00:00-06:00"
    text = "\n".join(log)
    assert "notificar-semana: revisadas=0" in text and "limpiar-cuentas: borradas=1" in text
    with app.state.sesiones() as db:
        assert auth.buscar_por_correo(db, "fantasma@sim.example") is None
    # Saturday -> Sunday closes through every hour of Sunday UTC (production runs notificar-domingo hourly)
    reloj.fijar(datetime.fromisoformat("2027-01-02T08:00"))
    log = dia.cerrar_dia(carpeta)
    assert sum("notificar-domingo" in line for line in log) == 14
    assert comun.abrir_reloj(carpeta).local().weekday() == 6


def test_state_and_prize_table_read_the_sim_database(sim):
    app, carpeta = sim
    client = TestClient(app, base_url="http://127.0.0.1:8031")
    client.post("/api/app/codigo", json={"correo": "ana@sim.example"})
    code = comun.ultimo_correo(carpeta, "ana@sim.example")["codigo"]
    client.post("/api/app/entrar", json={"correo": "ana@sim.example", "codigo": code})
    with app.state.sesiones() as db:
        assert db.scalar(select(Usuario.verificado).where(Usuario.correo == "ana@sim.example")) is not None
    states = dia.read_state(carpeta)
    assert [s["correo"] for s in states] == ["ana@sim.example"]
    assert states[0]["viaje"] is None and states[0]["semana"]["km_correr"] == 0
    assert "ana@sim.example" in dia.format_state(states, comun.abrir_reloj(carpeta))
    items, accounts = dia.prize_table(carpeta)
    assert [a["correo"] for a in accounts] == ["ana@sim.example"]
    kinds = {(i["tipo"], i["zona"]) for i in items}
    assert {("premio", "yucatan"), ("sello", "holanda"), ("ropa", "camino_primitivo")} <= kinds
    assert {"baile1", "baile2", "baile3", "mascota", "oro"} <= {i["id"] for i in items if i["tipo"] == "premio" and i["zona"] == "yucatan"}
    assert "jade" in {i["id"] for i in items if i["tipo"] == "ropa"}
    assert "g:cancun" in {i["id"] for i in items if i["tipo"] == "sello"}   # group routes are listed apart from personal ones
    assert "yucatan" in dia.format_prizes(items, accounts)


def test_a_simulated_watch_activity_passes_the_apps_own_validation():
    from web.sources import standard

    start = datetime.fromisoformat("2026-12-30T06:30:00").replace(tzinfo=timezone(timedelta(hours=-6)))
    body = actividad.build_activity("ana@sim.example", start, 5.0, 32, "correr", "America/Merida")
    parsed = standard.activity(body, datetime(2026, 12, 30, 14, 0))
    assert parsed["distancia_m"] == 5000 and parsed["fecha"].isoformat() == "2026-12-30" and parsed["tipo"] == "correr"


def test_the_run_pointer_and_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("SIM_BASE", str(tmp_path))
    monkeypatch.delenv("SIM_RUN", raising=False)
    with pytest.raises(comun.SimError):
        comun.run_dir()
    (tmp_path / "ACTUAL").write_text(str(tmp_path / "sesion"))
    assert comun.run_dir() == tmp_path / "sesion"
    assert comun.run_dir("otra") == tmp_path / "otra"


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_the_phone_scripts_are_valid_javascript():
    for name in ("telefono.js", "telefono_pagina.js"):
        r = subprocess.run(["node", "--check", str(ROOT / "scripts" / "sim" / name)], capture_output=True, text=True, timeout=30)
        assert r.returncode == 0, r.stderr


def test_web_push_is_recorded_and_the_fake_subscription_survives(sim):
    from web import push
    from web.modelos import SuscripcionPush

    app, carpeta = sim
    client = TestClient(app, base_url="https://testserver")
    client.post("/api/app/codigo", json={"correo": "ana@sim.example"})
    code = comun.ultimo_correo(carpeta, "ana@sim.example")["codigo"]
    client.post("/api/app/entrar", json={"correo": "ana@sim.example", "codigo": code})
    dia.subscribe(carpeta, "ana@sim.example")
    dia.subscribe(carpeta, "ana@sim.example")   # idempotent
    settings, sesiones, reloj = comun.abrir_db(carpeta)
    with sesiones() as db:
        assert db.scalars(select(SuscripcionPush)).all().__len__() == 1
        u = auth.buscar_por_correo(db, "ana@sim.example")
        sent = push.notificar(db, settings, u, "chat", lambda idioma: ("Hola", "mundo"), "/", "t", mandar=comun.grabador_push(carpeta, reloj))
        assert sent == 2   # FCM + Web Push, both accepted
        assert len(db.scalars(select(SuscripcionPush)).all()) == 1   # not purged as a dead/foreign endpoint
        db.delete(db.scalars(select(SuscripcionPush)).one())
        db.commit()
    dia.subscribe(carpeta, "ana@sim.example")   # re-creates the missing row
    with sesiones() as db:
        assert len(db.scalars(select(SuscripcionPush)).all()) == 1
    assert sorted(x["canal"] for x in comun.leer_log(carpeta / "push.log")) == ["fcm", "web"]
