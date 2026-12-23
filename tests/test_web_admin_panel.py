"""/admin/panel (web/admin_panel.py): admin only, content with seeded people, few queries."""
from datetime import date, datetime, timedelta

import sqlalchemy as sa

from ayudas import HOY, listo
from web.modelos import (ActividadManual, Cambio, ConexionFuente, DatoGarmin, Grupo, Noche, Plan, Sincronizacion, SourceDiagnostic, Subida,
                         UsoDiario, Usuario)

DAY = HOY.date()


def _seed(web_ctx):
    admin, client = listo(web_ctx, "pedro@example.com")
    ana, ana_client = listo(web_ctx, "ana-secreta@x.com")
    beto, _ = listo(web_ctx, "beto@x.com")
    carla, _ = listo(web_ctx, "carla@x.com")
    listo(web_ctx, "robot@algo.test")
    now = datetime.combine(DAY, datetime.min.time()) + timedelta(hours=12)
    with web_ctx.sesiones() as db:
        person = db.get(Usuario, ana)
        person.nombre, person.apellido = "Ana", "Prueba"
        db.add(UsoDiario(usuario_id=ana, dia=DAY, evento="abrir", veces=1))
        db.add(UsoDiario(usuario_id=beto, dia=DAY - timedelta(days=20), evento="abrir", veces=1))
        db.add(ActividadManual(usuario_id=ana, fecha=DAY - timedelta(days=1), tipo="correr", duracion_s=1800, origen="apple",
                               source_id="a", nota="nota-privada", creada=now))
        db.add(Noche(usuario_id=ana, fecha=DAY, dormido_s=25000, fuente="apple", actualizado=now))
        db.add(SourceDiagnostic(usuario_id=ana, fuente="apple", datos={"app": "1.0.7"}, creado=now))
        db.add(ConexionFuente(usuario_id=beto, key_hash="k", last_used_at=now - timedelta(days=30)))
        db.add(ActividadManual(usuario_id=beto, fecha=DAY - timedelta(days=30), tipo="caminar", duracion_s=900, origen="hc",
                               source_id="b", creada=now - timedelta(days=30)))
        db.add(Subida(usuario_id=carla, motor="x", fecha=now - timedelta(days=1)))
        db.add(DatoGarmin(usuario_id=carla, tipo="actividad", clave="9", contenido={
            "startTimeLocal": "2026-11-20 07:00:00", "activityType": {"typeKey": "running"}, "activityName": "nombre-privado"}))
        db.add(DatoGarmin(usuario_id=carla, tipo="sueno", clave="2026-11-19", contenido={"sleepTimeSeconds": 20000}))
        db.add(DatoGarmin(usuario_id=carla, tipo="sueno", clave="2026-11-24", contenido={"sleepTimeSeconds": None}))
        db.execute(sa.delete(Plan).where(Plan.usuario_id != ana))   # `listo` gives everyone a plan
        db.commit()
    return {"admin": admin, "ana": ana, "beto": beto, "carla": carla}, client, ana_client


def test_only_the_admin_sees_the_panel(web_ctx):
    ids, client, other = _seed(web_ctx)
    for url in ("/admin/panel", f"/admin/panel/{ids['ana']}"):
        assert client.get(url).status_code == 200
        assert other.get(url).status_code == 404
        assert web_ctx.cliente().get(url).status_code == 404
    assert client.get("/admin/panel/99999").status_code == 404
    assert 'href="/admin/panel"' in client.get("/admin").text


def test_figures_sources_and_people(web_ctx):
    from web import admin_panel
    ids, client, _ = _seed(web_ctx)
    with web_ctx.sesiones() as db:
        r = admin_panel.overview(db, DAY, datetime.combine(DAY, datetime.min.time()) + timedelta(hours=18))
    assert r["figures"]["accounts"] == 4   # the .test account does not count
    assert (r["figures"]["today"], r["figures"]["d7"], r["figures"]["d30"]) == (1, 1, 2)
    assert r["sources"] == {"apple": 1, "hc": 1, "tube": 1, "manual_only": 0}
    assert [p["id"] for p in r["stopped"]] == [ids["beto"]]
    assert len(r["bars"]) == 90 and r["bars"][-1]["n"] == 1
    rows = {p["id"]: p for p in r["people"]}
    ana, carla = rows[ids["ana"]], rows[ids["carla"]]
    assert ana["name"] == "Ana Prueba" and ana["version"] == "1.0.7" and ana["plan"] and ana["last_night"] == DAY.isoformat()
    assert ana["last_workout"] == (DAY - timedelta(days=1)).isoformat()
    assert carla["last_workout"] == "2026-11-20" and carla["last_night"] == "2026-11-19" and not carla["plan"]
    assert r["people"][0]["id"] == ids["ana"]   # most recently seen first
    page = client.get("/admin/panel").text
    assert "ana-secreta@x.com" in page and "Ana Prueba" in page and "robot@algo.test" not in page


def test_person_card_has_no_names_or_notes_of_activities(web_ctx):
    ids, client, _ = _seed(web_ctx)
    ana = client.get(f"/admin/panel/{ids['ana']}").text
    assert "1.0.7" in ana and "<dd data-nights>1</dd>" in ana and "correr" in ana and "nota-privada" not in ana
    carla = client.get(f"/admin/panel/{ids['carla']}").text
    assert "running" in carla and "nombre-privado" not in carla


def test_main_page_query_count_does_not_grow_with_people(web_ctx):
    _, client, _ = _seed(web_ctx)

    def queries() -> int:
        seen = []

        def note(*args):
            seen.append(args[2])
        sa.event.listen(web_ctx.motor, "before_cursor_execute", note)
        try:
            assert client.get("/admin/panel").status_code == 200
        finally:
            sa.event.remove(web_ctx.motor, "before_cursor_execute", note)
        return len(seen)

    queries()   # the first request may also touch the session
    before = queries()
    for n in range(8):
        uid, _ = listo(web_ctx, f"extra{n}@x.com")
        with web_ctx.sesiones() as db:
            db.add(SourceDiagnostic(usuario_id=uid, fuente="hc", datos={}))
            db.add(Noche(usuario_id=uid, fecha=date(2026, 11, 1), fuente="hc"))
            db.commit()
    assert queries() == before
    assert before <= 35


def test_retention_counts_only_finished_weeks():
    from web import admin_panel_health
    signup = DAY - timedelta(days=16)   # 2026-11-09, a Monday
    rows = [{"id": 1, "signup": signup.isoformat()}, {"id": 2, "signup": signup.isoformat()}]
    actives = {signup: {1, 2}, signup + timedelta(days=8): {1}, DAY: {2}}
    cohorts = admin_panel_health.retention(rows, actives, DAY)
    cohort = next(c for c in cohorts if c["week"] == signup.isoformat())
    assert cohort["created"] == 2 and len(cohort["cells"]) == 9
    assert cohort["cells"][0] == {"came": 2, "of": 2} and cohort["cells"][1] == {"came": 1, "of": 2}
    assert cohort["cells"][2] is None   # week 2 is not over yet


def test_features_and_health(web_ctx):
    from web import admin_panel
    ids, client, _ = _seed(web_ctx)
    now = datetime.combine(DAY, datetime.min.time()) + timedelta(hours=12)
    with web_ctx.sesiones() as db:
        db.add(Cambio(atleta_id=ids["ana"], via="web", descripcion="Plan nuevo (motor v6): nivel base", fecha=now))
        db.add(Cambio(atleta_id=ids["ana"], via="coach", descripcion="x", fecha=now))
        db.add(Grupo(nombre="g", creado_por=ids["ana"], creado=now))
        db.add(Grupo(nombre="old", creado_por=ids["ana"], creado=now - timedelta(days=60)))
        db.add(Subida(usuario_id=ids["carla"], ok=False, fecha=now, error="x"))
        db.add(Sincronizacion(usuario_id=ids["carla"], tipo="normal", estado="error", error="sin_key", creada=now))
        db.add(SourceDiagnostic(usuario_id=ids["beto"], fuente="hc", datos={"app": "1.0.9", "error": "sin permiso"}, creado=now))
        db.commit()
        r = admin_panel.overview(db, DAY, now)
    use = {f["key"]: (f["entries"], f["people"]) for f in r["features"]}
    assert use["plans"] == (1, 1) and use["coach"] == (1, 1) and use["groups"] == (1, 1) and use["manual"] == (0, 0)
    health = r["health"]
    assert (health["failed_uploads"], health["failed_upload_people"]) == (1, 1)
    assert health["failed_syncs"] == [("sin_key", 1)]
    assert [p["id"] for p in health["phone_errors"]] == [ids["beto"]]
    assert {(v["platform"], v["version"]) for v in health["versions"]} == {("apple", "1.0.7"), ("hc", "1.0.9")}
    page = client.get("/admin/panel").text
    assert "sin permiso" in page and 'data-health="failed_uploads">1<' in page
