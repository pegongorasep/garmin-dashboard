"""The tube lets go by itself once the phone delivers data, and reminds the person until their GitHub copy stops running."""
import json
from datetime import timedelta

import httpx
from sqlalchemy import select

from ayudas import HOY, LLAVE, auth_tubo, csrf_de, listo, paquete_chico, subir, token_tubo
from test_web_sources import act, body, sleep_body
from web import calculo, cuenta, tubo
from web.github_app import GitHubApp
from web.modelos import Cambio, DatoGarmin, Subida, Usuario

NOW = HOY.replace(tzinfo=None)


class FakeGitHub:
    def __init__(self, error=None):
        self.error, self.disabled = error, []

    def deshabilitar(self, installation_id, repo):
        self.disabled.append((installation_id, repo))
        if self.error:
            raise self.error


def connected(ctx, *, tube=True, error=None):
    uid, cl = listo(ctx)
    ctx.app.state.github_app = FakeGitHub(error)
    if tube:
        with ctx.sesiones() as db:
            u = db.get(Usuario, uid)
            u.repo, u.repo_id, u.gh_instalacion, u.historial_pendiente = "amigo/garmin-prueba", 777, 55, True
            db.add(DatoGarmin(usuario_id=uid, tipo="actividad", clave="0123456789abcdef", contenido=paquete_chico()["archivos"]["activities"][0]))
            db.commit()
    key = cl.post("/api/app/conexion").json()["conexion"]
    return uid, cl, {"X-Ahi-Conexion": key}


def phone(cl, headers, data=None):
    return cl.post("/api/app/actividades", content=json.dumps(data or body(act())), headers=headers)


def clock(ctx, **delta):
    moment = HOY + timedelta(**delta)
    ctx.app.state.reloj = lambda: moment
    return moment


def reminder(cl):
    return cl.get("/data.json").json()["ui"].get("tube_farewell")


def row(ctx, uid):
    """The person while a farewell is pending, else None."""
    with ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        return u if u.tube_released_at else None


def knock(ctx, **claims):
    return ctx.cliente().post("/api/tubo/instrucciones", headers=auth_tubo(token_tubo(ctx, LLAVE, **claims)))


def test_phone_upload_releases_the_tube_and_keeps_the_data(ctx):
    uid, cl, key = connected(ctx)
    assert phone(cl, key).status_code == 200
    with ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        assert (u.repo, u.repo_id, u.gh_instalacion, u.historial_pendiente) == (None, None, None, False)
        assert db.scalar(select(DatoGarmin.id).where(DatoGarmin.usuario_id == uid))
        assert tubo.usage(db, HOY)["linked"] == 0
        changes = [c.descripcion for c in db.scalars(select(Cambio).where(Cambio.atleta_id == uid))]
        assert changes.count("Garmin desconectado: tus datos ya llegan por el celular") == 1
    assert ctx.app.state.github_app.disabled == [(55, "amigo/garmin-prueba")]
    assert phone(cl, key).status_code == 200   # idempotent: nothing left to release
    assert len(ctx.app.state.github_app.disabled) == 1
    saved = row(ctx, uid)
    assert (saved.former_repo, saved.former_repo_id, saved.tube_retry_at) == ("amigo/garmin-prueba", 777, None)
    notice = reminder(cl)
    assert notice["texto"].startswith("Tus datos ya llegan") and notice["guia"]["url"] == "/copia-github"


def test_sleep_alone_keeps_the_tube_until_workouts_arrive_from_the_phone(ctx):
    uid, cl, key = connected(ctx)
    assert cl.post("/api/app/sueno", content=json.dumps(sleep_body()), headers=key).status_code == 200
    assert row(ctx, uid) is None   # their runs may still come only through the tube
    assert phone(cl, key).status_code == 200
    assert row(ctx, uid).former_repo_id == 777


def test_github_failure_does_not_break_the_upload(ctx):
    uid, cl, key = connected(ctx, error=httpx.ConnectTimeout("slow"))
    r = phone(cl, key)
    assert r.status_code == 200 and r.json()["nuevas"] == 1
    assert row(ctx, uid) is not None


def test_uploads_that_do_not_release(ctx):
    uid, cl, key = connected(ctx)
    assert phone(cl, {}).status_code == 200                      # old app: no connection header
    assert phone(cl, key, body()).status_code == 200             # nothing arrived from the phone
    assert phone(cl, key, {"fuente": "nope"}).status_code == 422
    assert phone(cl, {"X-Ahi-Conexion": "other"}).status_code == 409
    assert row(ctx, uid) is None and not ctx.app.state.github_app.disabled
    with ctx.sesiones() as db:
        assert db.get(Usuario, uid).repo_id == 777


def test_without_a_tube_nothing_happens(ctx):
    uid, cl, key = connected(ctx, tube=False)
    assert phone(cl, key).status_code == 200
    assert row(ctx, uid) is None and not ctx.app.state.github_app.disabled and reminder(cl) is None


def test_old_repo_is_still_rejected_and_stores_nothing(ctx):
    uid, cl, key = connected(ctx)
    phone(cl, key)
    with ctx.sesiones() as db:
        before = [d.id for d in db.scalars(select(DatoGarmin))]
    r = subir(ctx.cliente(), token_tubo(ctx, LLAVE), paquete_chico())
    assert r.status_code == 403 and r.json() == {"error": "repo no vinculado"}
    with ctx.sesiones() as db:
        assert db.scalar(select(Subida.id)) is None and [d.id for d in db.scalars(select(DatoGarmin))] == before


def test_attempts_keep_the_reminder_and_silence_clears_it(ctx):
    uid, cl, key = connected(ctx)
    phone(cl, key)
    clock(ctx, hours=40)
    assert knock(ctx, repository_id="999").status_code == 403    # a random repo stamps nobody
    assert row(ctx, uid).tube_retry_at is None
    assert knock(ctx).status_code == 403
    assert row(ctx, uid).tube_retry_at == NOW + timedelta(hours=40)
    clock(ctx, hours=80)                                         # 40 h after the last attempt
    assert reminder(cl)["texto"].startswith("Tu copia de GitHub sigue corriendo")
    with ctx.sesiones() as db:
        assert tubo.usage(db, ctx.app.state.reloj())["still_running"] == 1
        assert "sigue corriendo: 1" in tubo.report(db, ctx.app.state.reloj())
    clock(ctx, hours=89)
    assert reminder(cl) is None and row(ctx, uid) is None


def test_never_seen_copy_is_forgotten_after_two_days(ctx):
    uid, cl, key = connected(ctx)
    phone(cl, key)
    clock(ctx, hours=47)
    assert reminder(cl)
    clock(ctx, hours=49)
    assert reminder(cl) is None and row(ctx, uid) is None


def test_not_now_hides_it_for_three_days(ctx):
    uid, cl, key = connected(ctx)
    phone(cl, key)
    csrf = csrf_de(cl.get("/ajustes").text)
    assert cl.post("/avisos/copia-github/luego", data={"csrf": "bad"}).status_code == 403
    assert cl.post("/avisos/copia-github/luego", data={"csrf": csrf}).status_code == 200
    assert reminder(cl) is None
    for hours in (30, 60):                                        # the copy keeps running meanwhile
        clock(ctx, hours=hours)
        knock(ctx)
        assert reminder(cl) is None
    clock(ctx, days=3, hours=1)
    assert reminder(cl)


def test_guide_and_settings_link(ctx):
    uid, cl, key = connected(ctx)
    phone(cl, key)
    page = cl.get("/copia-github").text
    assert "https://github.com/amigo/garmin-prueba/settings" in page and "https://github.com/settings/installations" in page
    assert 'href="/copia-github"' in cl.get("/ajustes").text
    clock(ctx, days=3)
    page = cl.get("/copia-github").text
    assert "amigo/garmin-prueba" not in page and "https://github.com/settings/repositories" in page
    assert 'href="/copia-github"' not in cl.get("/ajustes").text
    assert ctx.cliente().get("/copia-github", follow_redirects=False).status_code == 303


def test_coach_view_reconnect_and_account_deletion(ctx):
    uid, cl, key = connected(ctx)
    phone(cl, key)
    with ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        assert "tube_farewell" not in calculo.calcular(db, u, pref=f"/a/{uid}", viaje=True, ahora_utc=NOW)["ui"]
        assert "tube_farewell" not in calculo.calcular(db, u, ahora_utc=NOW)["ui"]   # MCP and others
        assert calculo.calcular(db, u, viaje=True, ahora_utc=NOW)["ui"]["tube_farewell"]
        tubo.vincular(db, u, "amigo/garmin-prueba", 777, None, "again")
        db.commit()
        assert u.tube_released_at is None and u.former_repo is None
        u.former_repo, u.former_repo_id, u.tube_released_at = "a/b", 1, NOW
        db.commit()
        cuenta.borrar_cuenta(db, u)
        assert db.get(Usuario, uid) is None


def test_disable_calls_github(ctx):
    seen = []

    def handler(request):
        seen.append((request.method, request.url.path))
        if request.method == "POST":
            return httpx.Response(201, json={"token": "t", "expires_at": "2099-01-01T00:00:00Z"})
        return httpx.Response(204)

    app = GitHubApp(ctx.settings, transport=httpx.MockTransport(handler))
    app.jwt_app = lambda: "jwt"
    app.deshabilitar(55, "amigo/garmin-prueba")
    assert seen[-1] == ("PUT", "/repos/amigo/garmin-prueba/actions/workflows/deploy.yml/disable")


def test_the_engine_repo_is_never_a_copy_to_delete(ctx):
    """The owner's tube lived in the repo that holds all the code: no reminder and no guide may point at it."""
    uid, cl, key = connected(ctx)
    with ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        u.repo = "PeGongoraSep/garmin-dashboard"
        db.commit()
    phone(cl, key)
    assert row(ctx, uid) is None
    assert reminder(cl) is None
    assert "garmin-dashboard" not in cl.get("/copia-github").text
    with ctx.sesiones() as db:   # a release stored before this rule existed
        u = db.get(Usuario, uid)
        u.former_repo, u.former_repo_id, u.tube_released_at = "pegongorasep/garmin-dashboard", 777, NOW
        db.commit()
    assert reminder(cl) is None
    assert "garmin-dashboard" not in cl.get("/copia-github").text
    assert row(ctx, uid) is None
