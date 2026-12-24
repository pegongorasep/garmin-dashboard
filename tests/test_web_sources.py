"""Sources F1: POST /api/app/actividades (phone-source standard upload)."""
import io
import json
import zipfile
from datetime import date, datetime, timedelta

from sqlalchemy import select

from ayudas import listo
from dashboard.metricas import noches
from web import calculo, cli, cuenta
from web.modelos import ActividadManual, ActivityHeartRate, DatoGarmin, Noche, RestingHeartRate, SourceDiagnostic, Usuario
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
    with web_ctx.sesiones() as db:   # the username works too, like the other read-only commands
        username = db.get(Usuario, uid).usuario
    assert cli.main(["diagnostico-fuentes", username], settings=web_ctx.settings, motor=web_ctx.motor) == 0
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


def _epoch(text):
    return int(datetime.fromisoformat(text).timestamp())


def sleep_body(**kw):
    night = [["ligero", _epoch("2026-11-24T23:00:00-06:00"), _epoch("2026-11-25T03:00:00-06:00"), "com.apple.health.X"],
             ["profundo", _epoch("2026-11-25T03:00:00-06:00"), _epoch("2026-11-25T06:00:00-06:00"), "com.apple.health.X"]]
    return {"fuente": "apple", "zona": "America/Mexico_City", "desde": "2026-11-22T18:00:00-06:00", "sueno": night,
            "vfc": [[_epoch("2026-11-25T02:00:00-06:00"), 48.2]], "vfc_tipo": "sdnn", **kw}


def send_sleep(cl, d, **kw):
    return cl.post("/api/app/sueno", content=d if isinstance(d, str) else json.dumps(d), **kw)


def stored_nights(ctx):
    with ctx.sesiones() as db:
        return list(db.scalars(select(Noche).order_by(Noche.fecha)))


def test_sleep_requires_session_and_own_key(web_ctx):
    assert send_sleep(web_ctx.cliente(), sleep_body()).status_code == 401
    uid, cl = listo(web_ctx)
    r = send_sleep(cl, sleep_body(), headers={"X-Ahi-Conexion": "nope"})
    assert r.status_code == 409 and r.json() == {"error": "otra_cuenta"} and stored_nights(web_ctx) == []
    assert send_sleep(cl, sleep_body(), headers={"X-Ahi-Conexion": _key(cl)}).json() == {"noches": 1}


def test_sleep_stores_and_resending_changes_nothing(web_ctx):
    uid, cl = listo(web_ctx)
    assert send_sleep(cl, sleep_body()).json() == {"noches": 1}
    n = stored_nights(web_ctx)[0]
    assert (n.fecha.isoformat(), n.dormido_s, n.ligero_s, n.profundo_s, n.rem_s, n.vfc_ms, n.vfc_tipo, n.fuente, n.app) == (
        "2026-11-25", 7 * 3600, 4 * 3600, 3 * 3600, 0, 48.2, "sdnn", "apple", "com.apple.health.X")
    assert send_sleep(cl, sleep_body()).json() == {"noches": 0}
    assert stored_nights(web_ctx)[0].actualizado == n.actualizado
    longer = sleep_body()
    longer["sueno"][1][2] += 1800
    assert send_sleep(cl, longer).json() == {"noches": 1}
    assert stored_nights(web_ctx)[0].dormido_s == 7 * 3600 + 1800


def test_sleep_only_one_permission_does_not_erase_the_other(web_ctx):
    uid, cl = listo(web_ctx)
    assert send_sleep(cl, sleep_body(vfc=[], vfc_tipo=None)).json() == {"noches": 1}
    n = stored_nights(web_ctx)[0]
    assert n.dormido_s == 7 * 3600 and n.vfc_ms is None and n.vfc_tipo is None
    send_sleep(cl, sleep_body(sueno=[]))
    n = stored_nights(web_ctx)[0]
    assert n.dormido_s == 7 * 3600 and n.vfc_ms == 48.2
    send_sleep(cl, sleep_body(vfc=[]))
    assert stored_nights(web_ctx)[0].vfc_ms == 48.2


def test_sleep_hrv_without_any_sleep_is_valid(web_ctx):
    uid, cl = listo(web_ctx)
    assert send_sleep(cl, sleep_body(sueno=[])).json() == {"noches": 1}
    n = stored_nights(web_ctx)[0]
    assert n.dormido_s is None and n.app is None and n.vfc_ms == 48.2
    assert send_sleep(cl, {"fuente": "hc", "zona": "UTC", "desde": "2026-11-22T00:00:00Z"}).json() == {"noches": 0}


def test_sleep_rejections(web_ctx):
    uid, cl = listo(web_ctx)
    t = _epoch("2026-11-25T01:00:00-06:00")
    cases = [
        ([], "cuerpo"), (sleep_body(fuente="x"), "fuente"), (sleep_body(zona="Mars/Base"), "zona"), (sleep_body(zona=None), "zona"),
        (sleep_body(zona=5), "zona"), (sleep_body(zona="America"), "zona"), (sleep_body(desde="ayer"), "fecha"),
        (sleep_body(desde="2026-11-22T18:00:00"), "fecha"), (sleep_body(desde="1990-01-01T00:00:00Z"), "fecha"),
        (sleep_body(desde="2030-01-01T00:00:00Z"), "fecha"), (sleep_body(sueno={"a": 1}), "sueno"),
        (sleep_body(sueno=[["ligero", t, t + 60]]), "sueno"), (sleep_body(sueno=[["siesta", t, t + 60, "a"]]), "sueno"),
        (sleep_body(sueno=[[["x"], t, t + 60, "a"]]), "sueno"), (sleep_body(sueno=[["ligero", "a", t, "a"]]), "sueno"),
        (sleep_body(sueno=[["ligero", t, t - 1, "a"]]), "sueno"), (sleep_body(sueno=[["ligero", t, t + 90_000, "a"]]), "sueno"),
        (sleep_body(sueno=[["ligero", 10**400, t, "a"]]), "sueno"), (sleep_body(sueno=[["ligero", 5, 10, "a"]]), "sueno"),
        (sleep_body(sueno=[["ligero", t, t + 60, "a" * 81]]), "sueno"), (sleep_body(sueno=[["ligero", t, t + 60, 3]]), "sueno"),
        (sleep_body(sueno=[["ligero", t, t + 60, "a"]] * 6001), "sueno"), (sleep_body(vfc=5), "vfc"), (sleep_body(vfc=[[t]]), "vfc"),
        (sleep_body(vfc=[[t, None]]), "vfc"), (sleep_body(vfc=[[t, 0]]), "vfc"), (sleep_body(vfc=[[t, 5000]]), "vfc"),
        (sleep_body(vfc=[[True, 40]]), "vfc"), (sleep_body(vfc=[[t, 40]] * 6001), "vfc"), (sleep_body(vfc_tipo="x"), "vfc_tipo"),
        (sleep_body(vfc_tipo=None), "vfc_tipo"),
    ]
    for body_, code in cases:
        web_ctx.app.state.__dict__.pop("limite_app_cuenta", None)
        r = send_sleep(cl, body_)
        assert (r.status_code, r.json()) == (422, {"error": code}), (code, str(body_)[:200])
    web_ctx.app.state.__dict__.pop("limite_app_cuenta", None)
    assert send_sleep(cl, "{nope").status_code == 400
    assert send_sleep(cl, "[" * 100_000 + "]" * 100_000).status_code in (400, 422)
    assert send_sleep(cl, sleep_body(sueno=[["ligero", t, t, "a"]], vfc=[])).json() == {"noches": 0}   # empty samples are skipped
    assert stored_nights(web_ctx) == []


def test_sleep_reaches_the_engine_and_changes_the_fingerprint(web_ctx):
    uid, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        before = calculo.huella(db, u, "2026-11-25")
    send_sleep(cl, sleep_body())
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        after = calculo.huella(db, u, "2026-11-25")
        assert after != before
        d = calculo.datos_de(db, u)
        assert d["sleep"] == [{"calendarDate": "2026-11-25", "sleepTimeSeconds": 7 * 3600, "deepSleepSeconds": 3 * 3600,
                               "lightSleepSeconds": 4 * 3600, "remSleepSeconds": 0, "awakeSleepSeconds": 0, "phone_stages": True}]
        assert d["hrv"] == [{"calendarDate": "2026-11-25", "lastNightAvg": 48.2, "phone_kind": "sdnn"}]   # one night: no range yet
    longer = sleep_body()
    longer["sueno"][1][2] += 1800
    send_sleep(cl, longer)
    with web_ctx.sesiones() as db:
        assert calculo.huella(db, db.get(Usuario, uid), "2026-11-25") != after
    r = cl.get("/data.json")
    assert r.status_code == 200 and "None–None" not in r.text and "com.apple.health" not in r.text


def test_engine_range_uses_same_kind_and_garmin_wins(web_ctx):
    uid, cl = listo(web_ctx)
    today = date(2026, 11, 25)
    with web_ctx.sesiones() as db:
        for i in range(1, 9):
            db.add(Noche(usuario_id=uid, fecha=today - timedelta(days=i), vfc_ms=40 + i, vfc_tipo="sdnn", fuente="apple", dormido_s=100))
            db.add(Noche(usuario_id=uid, fecha=today - timedelta(days=40 + i), vfc_ms=200, vfc_tipo="sdnn", fuente="apple"))
        db.add(Noche(usuario_id=uid, fecha=today, vfc_ms=44, vfc_tipo="sdnn", fuente="apple", dormido_s=25000))
        db.add(Noche(usuario_id=uid, fecha=today + timedelta(days=1), vfc_ms=44, vfc_tipo="rmssd", fuente="hc"))
        db.add(DatoGarmin(usuario_id=uid, tipo="sueno", clave="2026-11-24", contenido={"calendarDate": "2026-11-24", "sleepTimeSeconds": 9}))
        db.add(DatoGarmin(usuario_id=uid, tipo="hrv", clave="2026-11-24", contenido={"calendarDate": "2026-11-24", "lastNightAvg": None}))
        db.commit()
        d = calculo.datos_de(db, db.get(Usuario, uid))
    hrv = {x["calendarDate"]: x for x in d["hrv"]}
    sleep = {x["calendarDate"]: x for x in d["sleep"]}
    assert hrv["2026-11-25"]["baseline"] == noches.hrv_range([48, 47, 46, 45, 44, 43, 42, 41])
    assert "baseline" not in hrv["2026-11-26"]   # rmssd has no earlier nights of its kind
    assert sleep["2026-11-24"]["sleepTimeSeconds"] == 9 and len([x for x in d["sleep"] if x["calendarDate"] == "2026-11-24"]) == 1
    assert hrv["2026-11-24"]["lastNightAvg"] == 41 and len([x for x in d["hrv"] if x["calendarDate"] == "2026-11-24"]) == 1


def test_recent_sleep_cli(web_ctx, capsys):
    uid, cl = listo(web_ctx)
    send_sleep(cl, sleep_body())
    assert cli.main(["sueno-reciente", "a@x.com", "--dias", "100000"], settings=web_ctx.settings, motor=web_ctx.motor) == 0
    lines = capsys.readouterr().out.strip().splitlines()
    assert json.loads(lines[1]) == {"fecha": "2026-11-25", "horas": 7.0, "min_profundo": 180, "min_ligero": 240, "min_rem": 0,
                                    "min_despierto": 0, "vfc_ms": 48.2, "vfc_tipo": "sdnn", "fuente": "apple",
                                    "app": "com.apple.health.X"}
    assert cli.main(["sueno-reciente", "nadie@x.com"], settings=web_ctx.settings, motor=web_ctx.motor) == 1
    assert len(stored_nights(web_ctx)) == 1


def test_sleep_export_and_account_delete(web_ctx):
    uid, cl = listo(web_ctx)
    send_sleep(cl, sleep_body())
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        z = zipfile.ZipFile(io.BytesIO(cuenta.zip_de(db, u)))
        assert json.loads(z.read("sueno_y_hrv.json"))[0]["dormido_s"] == 7 * 3600
        cuenta.borrar_cuenta(db, u)
        assert db.scalar(select(Noche)) is None


# --- impossible pace through the app path: stored but hidden (it counts for nothing), same threshold as the manual form ---

def test_impossible_pace_is_stored_hidden_and_not_notified(web_ctx, monkeypatch):
    from web import avisos
    sent = []
    monkeypatch.setattr(avisos, "avisar_actividad", lambda db, request, u, acts: sent.append(acts))
    uid, cl = listo(web_ctx)
    fast = act("fast", tipo="caminar", distancia_m=4000, duracion_s=240, inicio="2026-11-25T07:00:00-06:00", fin="2026-11-25T07:04:00-06:00")
    r = send(cl, body(fast))
    assert r.status_code == 200 and r.json()["nuevas"] == 1 and r.json()["avisar"] == []   # accepted: old builds keep working
    assert [(x.source_id, x.oculta) for x in rows(web_ctx)] == [("fast", True)]
    assert sent == []
    with web_ctx.sesiones() as db:
        from web import manual
        assert manual.de_persona(db, uid) == []
    # a legit fast run and a short sprint stay visible; fixing the numbers un-hides the same row
    ok = act("ok", distancia_m=5000, duracion_s=1200, inicio="2026-11-26T07:00:00-06:00", fin="2026-11-26T07:20:00-06:00")
    sprint = act("sprint", distancia_m=200, duracion_s=30, inicio="2026-11-24T07:00:00-06:00", fin="2026-11-24T07:00:30-06:00")
    assert send(cl, body(ok, sprint)).status_code == 200
    assert {x.source_id: x.oculta for x in rows(web_ctx)} == {"fast": True, "ok": False, "sprint": False}
    assert send(cl, body({**fast, "distancia_m": 400})).json()["actualizadas"] == 1
    assert {x.source_id: x.oculta for x in rows(web_ctx)}["fast"] is False
