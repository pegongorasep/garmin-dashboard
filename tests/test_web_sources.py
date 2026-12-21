"""Sources F1: POST /api/app/actividades (phone-source standard upload)."""
import io
import json
import zipfile

from sqlalchemy import select

from ayudas import listo
from web import cli, cuenta
from web.modelos import ActividadManual, ActivityHeartRate, RestingHeartRate, SourceDiagnostic, Usuario
from web.sources import standard


def act(i="a1", **kw):
    d = {"id": i, "inicio": "2026-11-25T07:00:00-06:00", "fin": "2026-11-25T07:30:00-06:00", "tipo": "correr", "distancia_m": 5000,
         "duracion_s": 1750, "app": "com.garmin.android.apps.connectmobile", "fc_prom": 150, "fc_max": 170}
    return {**d, **kw}


def body(*acts, **kw):
    return {"fuente": "hc", "actividades": list(acts), **kw}


def send(cl, d):
    return cl.post("/api/app/actividades", content=json.dumps(d))


def rows(ctx):
    with ctx.sesiones() as db:
        return list(db.scalars(select(ActividadManual).order_by(ActividadManual.id)))


def test_requires_auth(web_ctx):
    assert send(web_ctx.cliente(), body(act())).status_code == 401


def test_validation_errors(web_ctx):
    uid, cl = listo(web_ctx)
    cases = [({"fuente": "x"}, "fuente"), (body(act(tipo="nope")), "tipo"), (body(act(distancia_m=None)), "distancia"),
             (body(act(inicio="2026-11-25T07:00:00")), "fecha"), (body(act(duracion_s=99999)), "duracion"),
             (body(act(inicio="2030-01-01T07:00:00Z", fin="2030-01-01T08:00:00Z")), "fecha"), (body(act(id="x" * 129)), "id"),
             (body(act(fc=[[0, 10]])), "fc"), (body(act(zona="Mars/Base")), "zona"), (body(act(fc_prom=300)), "fc"),
             (body(*[act(str(i)) for i in range(201)]), "actividades")]
    for d, code in cases:
        r = send(cl, d)
        assert (r.status_code, r.json()["error"]) == (422, code), code
    assert send(cl, body(act(fc=[[0, 100]] * 20001))).status_code == 422
    assert not rows(web_ctx)


def test_insert_and_local_date(web_ctx):
    uid, cl = listo(web_ctx)
    r = send(cl, body(act(inicio="2026-11-25T21:30:00-06:00", fin="2026-11-25T22:00:00-06:00"), act("b", tipo="gimnasio", distancia_m=None)))
    assert r.status_code == 200 and r.json()["nuevas"] == 2
    a, b = rows(web_ctx)
    assert (a.usuario_id, a.origen, a.source_id, a.fecha.isoformat(), a.fc_max) == (uid, "hc", "a1", "2026-11-25", 170)
    assert a.inicio.isoformat() == "2026-11-26T03:30:00" and b.distancia_m is None
    d = standard.activity(act(inicio="2026-11-25T23:30:00-06:00", fin="2026-11-26T00:00:00-06:00", zona="Europe/Madrid"), standard.datetime(2026, 11, 26))
    assert d["fecha"].isoformat() == "2026-11-26"


def test_idempotent_and_update(web_ctx):
    uid, cl = listo(web_ctx)
    send(cl, body(act()))
    first = rows(web_ctx)[0].actualizada
    r = send(cl, body(act()))
    assert r.json()["iguales"] == 1 and len(rows(web_ctx)) == 1 and rows(web_ctx)[0].actualizada == first
    r = send(cl, body(act(distancia_m=5200, fc=[[0, 100], [60, 140]])))
    assert r.json()["actualizadas"] == 1
    r = send(cl, body(act(distancia_m=5200, fc=[[0, 100], [60, 140], [120, 150]])))
    assert r.json()["iguales"] == 1
    with web_ctx.sesiones() as db:
        f = db.scalar(select(ActividadManual))
        assert f.distancia_m == 5200 and f.actualizada > first
        assert len(db.scalar(select(ActivityHeartRate.samples))) == 3
    assert send(cl, {"fuente": "apple", "actividades": [act()]}).json()["nuevas"] == 1   # same id, other source


def test_delete(web_ctx):
    uid, cl = listo(web_ctx)
    send(cl, body(act("a"), act("b", fc=[[0, 100]])))
    r = send(cl, {"fuente": "hc", "borradas": ["b", "zzz"]})
    assert r.json()["borradas"] == 1
    with web_ctx.sesiones() as db:
        assert [f.source_id for f in db.scalars(select(ActividadManual))] == ["a"]
        assert db.scalar(select(ActivityHeartRate)) is None


def test_resting(web_ctx):
    uid, cl = listo(web_ctx)
    send(cl, body(reposo=[{"fecha": "2026-11-24", "bpm": 55}]))
    assert send(cl, body(reposo=[{"fecha": "2026-11-24", "bpm": 52}, {"fecha": "2026-11-23", "bpm": 56}])).json()["reposo"] == 2
    with web_ctx.sesiones() as db:
        assert sorted((r.fecha.isoformat(), r.bpm) for r in db.scalars(select(RestingHeartRate))) == [("2026-11-23", 56), ("2026-11-24", 52)]
    assert send(cl, body(reposo=[{"fecha": "2026-11-24", "bpm": 5}])).status_code == 422


def test_diagnostics_cap_and_cli(web_ctx, capsys):
    uid, cl = listo(web_ctx)
    for i in range(25):
        send(cl, body(diagnostico={"n": i, "perm": ["a", "b"], "bad": {"x": 1}, "txt": "y" * 500}))
    with web_ctx.sesiones() as db:
        ds = list(db.scalars(select(SourceDiagnostic).order_by(SourceDiagnostic.id)))
        assert len(ds) == 20 and ds[0].datos["n"] == 5 and "bad" not in ds[0].datos and len(ds[0].datos["txt"]) == 100
    assert cli.main(["diagnostico-fuentes", "a@x.com"], settings=web_ctx.settings, motor=web_ctx.motor) == 0
    assert len(capsys.readouterr().out.strip().splitlines()) == 20


def test_recent_activities_cli(web_ctx, capsys):
    uid, cl = listo(web_ctx)
    send(cl, body(act("a"), act("b", distancia_m=5100)))
    assert cli.main(["actividades-recientes", "a@x.com", "--dias", "100000"], settings=web_ctx.settings, motor=web_ctx.motor) == 0
    lines = [json.loads(x) for x in capsys.readouterr().out.strip().splitlines()[1:]]
    assert [(x["origen"], x["km"], x["source_id"]) for x in lines] == [("hc", 5.0, "a"), ("hc", 5.1, "b")]
    assert cli.main(["actividades-recientes", "nadie@x.com"], settings=web_ctx.settings, motor=web_ctx.motor) == 1
    with web_ctx.sesiones() as db:
        db.get(Usuario, uid).nombre = "Daniela"
        db.commit()
    assert cli.main(["actividades-recientes", "daniela", "--dias", "100000"], settings=web_ctx.settings, motor=web_ctx.motor) == 0
    assert len(capsys.readouterr().out.strip().splitlines()) == 3


def test_new_only_notifies_once(web_ctx, monkeypatch):
    from web import avisos
    calls = []
    monkeypatch.setattr(avisos, "avisar_actividad", lambda db, request, u, acts: calls.append(acts))
    uid, cl = listo(web_ctx)
    send(cl, body(act()))
    send(cl, body(act(distancia_m=5100)))
    assert len(calls) == 1 and calls[0][0]["km"] == 5.0


def test_privacy_hr_not_in_data_json(web_ctx):
    uid, cl = listo(web_ctx)
    send(cl, body(act(fc=[[0, 123], [60, 177]])))
    j = cl.get("/data.json")
    assert j.status_code == 200 and '"177"' not in j.text and "[60, 177]" not in j.text and "samples" not in j.text


def test_export_and_account_delete(web_ctx):
    uid, cl = listo(web_ctx)
    send(cl, body(act(fc=[[0, 100]]), reposo=[{"fecha": "2026-11-24", "bpm": 55}], diagnostico={"a": 1}))
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        z = zipfile.ZipFile(io.BytesIO(cuenta.zip_de(db, u)))
        assert json.loads(z.read("frecuencia_cardiaca_actividades.json"))[0]["muestras"] == [[0, 100]]
        assert json.loads(z.read("frecuencia_cardiaca_reposo.json"))[0]["bpm"] == 55
        assert json.loads(z.read("diagnosticos_fuentes.json"))
        cuenta.borrar_cuenta(db, u)
        for m in (ActividadManual, ActivityHeartRate, RestingHeartRate, SourceDiagnostic):
            assert db.scalar(select(m)) is None


def test_avisar_lists_only_new_visible_runs_and_walks(web_ctx, monkeypatch):
    from web import avisos
    monkeypatch.setattr(avisos, "avisar_actividad", lambda db, request, u, acts: None)
    uid, cl = listo(web_ctx)
    r = send(cl, body(act("a", fc=[[0, 100], [60, 140]]), act("w", tipo="caminar", distancia_m=2340, inicio="2026-11-26T07:00:00-06:00", fin="2026-11-26T07:30:00-06:00"),
                      act("g", tipo="gimnasio", distancia_m=None, inicio="2026-11-23T07:00:00-06:00", fin="2026-11-23T07:30:00-06:00")))
    assert r.status_code == 200, r.text
    assert r.json()["avisar"] == [{"tipo": "correr", "km": 5.0}, {"tipo": "caminar", "km": 2.3}]
    assert send(cl, body(act("a", distancia_m=5100, fc=[[0, 100], [60, 140]]))).json()["avisar"] == []   # rewrite: no notice
    # an outing from the ▶ button of the same minutes with heart rate wins over a phone-source row without it: hidden, no notice
    from datetime import datetime
    from web.modelos import ActividadManual
    with web_ctx.sesiones() as db:
        db.add(ActividadManual(usuario_id=uid, fecha=datetime(2026, 11, 22).date(), tipo="correr", distancia_m=5000, duracion_s=1800, origen="app",
                               source_id="o1", inicio=datetime(2026, 11, 22, 13, 0), fin=datetime(2026, 11, 22, 13, 30), fc_prom=150, zona="America/Mexico_City"))
        db.commit()
    r = send(cl, body(act("late", inicio="2026-11-22T07:00:00-06:00", fin="2026-11-22T07:30:00-06:00", fc_prom=None, fc_max=None)))
    assert r.status_code == 200 and r.json()["nuevas"] == 1 and r.json()["avisar"] == []


# --- A1: Health connection key checked on every upload ---

def _key(cl):
    r = cl.post("/api/app/conexion")
    assert r.status_code == 200, r.text
    return r.json()["conexion"]


def _send_key(cl, key, d=None):
    return cl.post("/api/app/actividades", content=json.dumps(d or body(act())), headers={"X-Ahi-Conexion": key})


def test_connection_key_needs_session(web_ctx):
    assert web_ctx.cliente().post("/api/app/conexion").status_code == 401
    assert web_ctx.cliente().post("/api/app/conexion/revocar", headers={"X-Ahi-Conexion": "x"}).status_code == 401


def test_upload_with_own_key_stores_and_marks_use(web_ctx):
    from web.modelos import ConexionFuente
    uid, cl = listo(web_ctx)
    key = _key(cl)
    assert _send_key(cl, key).status_code == 200 and len(rows(web_ctx)) == 1
    with web_ctx.sesiones() as db:
        c = db.scalar(select(ConexionFuente))
        assert c.last_used_at is not None and c.usuario_id == uid
        assert c.key_hash != key and key not in c.key_hash   # only the hash is stored


def test_upload_with_other_accounts_key_is_409(web_ctx):
    uid, cl = listo(web_ctx)
    key = _key(cl)
    _, cl2 = listo(web_ctx, correo="b@x.com")
    r = _send_key(cl2, key)
    assert (r.status_code, r.json()) == (409, {"error": "otra_cuenta"}) and not rows(web_ctx)


def test_upload_with_unknown_or_revoked_key_is_409(web_ctx):
    uid, cl = listo(web_ctx)
    assert _send_key(cl, "nope").status_code == 409
    key = _key(cl)
    r = cl.post("/api/app/conexion/revocar", headers={"X-Ahi-Conexion": key})
    assert r.status_code == 200
    assert cl.post("/api/app/conexion/revocar", headers={"X-Ahi-Conexion": key}).status_code == 200   # idempotent
    assert _send_key(cl, key).status_code == 409 and not rows(web_ctx)


def test_revoke_does_not_touch_other_accounts_key(web_ctx):
    uid, cl = listo(web_ctx)
    key = _key(cl)
    _, cl2 = listo(web_ctx, correo="b@x.com")
    cl2.post("/api/app/conexion/revocar", headers={"X-Ahi-Conexion": key})
    assert _send_key(cl, key).status_code == 200


def test_upload_without_header_still_works(web_ctx):
    uid, cl = listo(web_ctx)
    assert send(cl, body(act())).status_code == 200


def test_connection_keys_in_export_and_delete(web_ctx):
    from web.modelos import ConexionFuente
    uid, cl = listo(web_ctx)
    key = _key(cl)
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        z = zipfile.ZipFile(io.BytesIO(cuenta.zip_de(db, u)))
        data = z.read("conexiones_fuente.json").decode()
        assert key not in data and "key_hash" not in data and json.loads(data)[0]["creada"]
        cuenta.borrar_cuenta(db, u)
        assert db.scalar(select(ConexionFuente)) is None
