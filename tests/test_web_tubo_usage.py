"""How many people still use the Garmin tube: the count that says when it can be deleted (/admin/uso and `tubo-reporte`)."""
from datetime import timedelta

from ayudas import HOY, listo
from web import cli, tubo
from web.modelos import ActividadManual, ConexionFuente, Subida, UsoDiario, Usuario

NOW = HOY.replace(tzinfo=None)


def person(ctx, email, *, days_ago=None, linked=True):
    uid, cl = listo(ctx, email)
    with ctx.sesiones() as db:
        if linked:
            u = db.get(Usuario, uid)
            u.repo, u.repo_id = f"p{uid}/garmin", 1000 + uid
        if days_ago is not None:
            db.add(Subida(usuario_id=uid, motor="x", fecha=NOW - timedelta(days=days_ago)))
        db.commit()
    return uid, cl


def seed(ctx):
    person(ctx, "solo@x.com", days_ago=1)
    key, _ = person(ctx, "llave@x.com", days_ago=2)
    run, _ = person(ctx, "corre@x.com", days_ago=3)
    person(ctx, "viejo@x.com", days_ago=40)               # connected but idle
    person(ctx, "suelto@x.com", days_ago=1, linked=False)   # already disconnected
    person(ctx, "robot@x.test", days_ago=1)
    with ctx.sesiones() as db:
        db.add(ConexionFuente(usuario_id=key, key_hash="k" * 64, last_used_at=NOW))
        db.add(ActividadManual(usuario_id=run, fecha=HOY.date(), tipo="correr", duracion_s=60, origen="apple", source_id="a", creada=NOW))
        db.add(UsoDiario(usuario_id=run, dia=HOY.date(), evento="abrir", veces=1))
        db.commit()


def test_counts(web_ctx):
    seed(web_ctx)
    with web_ctx.sesiones() as db:
        r = tubo.usage(db, HOY)
    assert r == {"days": 14, "linked": 4, "using": 3, "with_phone": 2, "only_tube": 1, "only_tube_opens": 0, "still_running": 0}


def test_cli_prints_only_counts(web_ctx, capsys):
    seed(web_ctx)
    assert cli.main(["tubo-reporte"], web_ctx.settings, web_ctx.motor) == 0
    out = capsys.readouterr().out
    assert "tubo conectado: 4" in out and "@" not in out


def test_admin_page_says_when_it_can_be_deleted(web_ctx):
    _, admin = listo(web_ctx, "pedro@example.com")
    assert "se puede borrar." in admin.get("/admin/uso").text and "Ya nadie lo usa" in admin.get("/admin/uso").text
    person(web_ctx, "solo@x.com", days_ago=1)
    assert "Todavía lo usan: 1" in admin.get("/admin/uso").text


def test_anyone_connected_can_disconnect_and_stops_counting(web_ctx):
    uid, cl = person(web_ctx, "sin-app@x.com", days_ago=1)   # connected the old way, without the GitHub App
    page = cl.get("/ajustes").text
    assert 'name="g-desc"' in page and "/ajustes/garmin/desconectar" in page
    from ayudas import csrf_de
    cl.post("/ajustes/garmin/desconectar", data={"csrf": csrf_de(page)})
    with web_ctx.sesiones() as db:
        assert tubo.usage(db, HOY)["linked"] == 0
