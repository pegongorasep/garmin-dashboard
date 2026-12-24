"""Rules agreed with Pedro on 2026-12-24 after the security review."""
from datetime import timedelta

import sqlalchemy as sa
from fastapi.testclient import TestClient

from ayudas import crear, csrf_de, entrar, liga, listo, sesion_grupos
from web import auth, inbody_haiku
from web.modelos import CorreoCuenta, LecturaInbody, MiembroGrupo, Sesion, Usuario, ahora
from web.sources import routes
from test_web_sources import act, body, send


def test_new_activities_per_account_have_a_daily_budget(web_ctx, monkeypatch):
    monkeypatch.setattr(routes, "NEW_PER_DAY", 3)
    _, cl = listo(web_ctx)
    assert send(cl, body(act("a"), act("b"), act("c"))).json()["nuevas"] == 3
    assert send(cl, body(act("d"))).status_code == 429          # the budget of new ones is spent
    _, other = listo(web_ctx, "otra@x.com")
    assert send(other, body(act("z"))).status_code == 200       # each account has its own


def test_budget_forgets_after_a_day():
    budget = routes.NewActivityBudget()
    budget.add(7, 5, now=1000.0)
    assert budget.spent(7, now=1000.0 + 3600) == 5
    assert budget.spent(7, now=1000.0 + 86401) == 0 and budget.spent(8, now=1000.0) == 0


def test_ai_readings_have_a_global_daily_cap(web_ctx):
    with web_ctx.sesiones() as db:
        for i in range(3):
            db.add(Usuario(correo=f"u{i}@x.com"))
        db.commit()
        ids = list(db.scalars(sa.select(Usuario.id)))
        assert inbody_haiku.lecturas_del_dia(db) == 0
        db.add(LecturaInbody(usuario_id=ids[0]))
        db.add(LecturaInbody(usuario_id=ids[1]))
        db.add(LecturaInbody(usuario_id=ids[2], creada=ahora() - timedelta(hours=30)))   # yesterday's does not count
        db.commit()
        assert inbody_haiku.lecturas_del_dia(db) == 2
    assert 0 < inbody_haiku.LECTURAS_HAIKU_DIA_GLOBAL < 1000


def test_removing_a_sign_in_method_closes_the_other_sessions(web_ctx):
    uid, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        intruder = auth.crear_sesion(db, u)                     # someone else holds a session of this account
        auth.agregar_correo(db, u, "intruso@x.com")
        db.commit()
        extra_id = db.scalar(sa.select(CorreoCuenta.id).where(CorreoCuenta.correo == "intruso@x.com"))
    token = csrf_de(cl.get("/cuenta/formas").text)
    r = cl.post("/cuenta/formas/quitar", data={"csrf": token, "id": extra_id}, follow_redirects=False)
    assert r.headers["location"].endswith("quitado")
    with web_ctx.sesiones() as db:
        left = list(db.scalars(sa.select(Sesion.id).where(Sesion.usuario_id == uid)))
        assert auth.hash_token(intruder) not in left and len(left) == 1   # only the one that removed it stays
    assert cl.get("/cuenta/formas").status_code == 200


def test_an_old_account_that_signs_in_from_an_invitation_still_taps_join(web_ctx):
    owner = sesion_grupos(web_ctx, "dueno@x.com")
    gid = crear(owner)
    token = liga(owner, gid)
    with web_ctx.sesiones() as db:
        db.add(Usuario(correo="vieja@x.com", nombre="Vera", apellido="Vieja", creado=ahora() - timedelta(days=30)))
        db.commit()
    cl = TestClient(web_ctx.app, base_url="https://ahilallevas.test")
    cl.get(f"/grupos/unirse/{token}")                           # logged out: the link leaves its cookie
    entrar(web_ctx, cl, "vieja@x.com")
    r = cl.get(f"/grupos/unirse/{token}?auto=1", follow_redirects=False)
    # Signing in to an account that already existed spends the link's cookie, so this is the «Unirme» page, not a silent join.
    assert r.status_code == 200 and "Los Fieras" in r.text
    with web_ctx.sesiones() as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(MiembroGrupo).where(MiembroGrupo.grupo_id == gid)) == 1
