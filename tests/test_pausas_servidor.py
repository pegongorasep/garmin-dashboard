"""Pauses phase 1: the server counts workout time without manual pauses (docs/PLAN_PAUSAS.md)."""
import json

from sqlalchemy import select

from ayudas import listo
from web import cli
from web.modelos import ActividadManual
from web.sources import pauses

from test_web_sources import act, body, rows, send   # noqa: F401


def test_counted_seconds_rule():
    f = pauses.counted_seconds
    assert f(1800, 1750) == 1750                       # old app: no pause fields
    assert f(1800, 1800, manual_s=300) == 1500         # manual pause is removed
    assert f(1800, 1800, auto_s=300) == 1800           # auto pause counts as time
    assert f(1800, 1800, manual_s=100, auto_s=300) == 1700
    assert f(1800, 1800, unknown_s=200) == 1600        # unknown kind: remove all
    assert f(1800, 1800, unknown_s=200, manual_s=50) == 1750   # the kinds win when present
    assert f(1800, 1800, manual_s=1800) == 1          # never below 1 s


def test_stores_counted_time_and_pauses(web_ctx):
    uid, cl = listo(web_ctx)
    assert send(cl, body(act("m", duracion_s=1800, pausa_manual_s=300, pausa_auto_s=60))).status_code == 200
    assert send(cl, body(act("u", duracion_s=1800, pausa_s=200))).status_code == 200
    assert send(cl, body(act("o"))).status_code == 200
    m, u, o = rows(web_ctx)
    assert (m.duracion_s, m.pausa_manual_s, m.pausa_auto_s, m.pausa_s) == (1500, 300, 60, None)
    assert (u.duracion_s, u.pausa_s) == (1600, 200)
    assert (o.duracion_s, o.pausa_manual_s, o.pausa_auto_s, o.pausa_s) == (1750, None, None, None)


def test_invalid_pauses(web_ctx):
    uid, cl = listo(web_ctx)
    for kw in ({"pausa_manual_s": -1}, {"pausa_s": "x"}, {"pausa_auto_s": True}, {"pausa_manual_s": 1000, "pausa_auto_s": 803},
               {"pausa_s": 1803}):
        r = send(cl, body(act(**kw)))
        assert (r.status_code, r.json()["error"]) == (422, "pausa"), kw
    assert send(cl, body(act(pausa_s=1802, pausa_manual_s=None))).status_code == 200   # within tolerance
    assert send(cl, body(act("n", pausa_manual_s=None, pausa_auto_s=None, pausa_s=None))).status_code == 200


def test_old_app_reupload_keeps_pauses(web_ctx):
    uid, cl = listo(web_ctx)
    send(cl, body(act(duracion_s=1800, pausa_manual_s=300)))
    r = send(cl, body(act(duracion_s=1800)))
    assert r.json()["iguales"] == 1
    (a,) = rows(web_ctx)
    assert (a.duracion_s, a.pausa_manual_s) == (1500, 300)
    send(cl, body(act(duracion_s=1800, pausa_manual_s=100)))   # a new reading updates both
    assert (rows(web_ctx)[0].duracion_s, rows(web_ctx)[0].pausa_manual_s) == (1700, 100)
    r = send(cl, body(act(duracion_s=1800, pausa_manual_s=100)))
    assert r.json()["iguales"] == 1


def test_recent_activities_shows_pauses(web_ctx):
    uid, cl = listo(web_ctx)
    send(cl, body(act(duracion_s=1800, pausa_manual_s=300, pausa_auto_s=5)))
    with web_ctx.sesiones() as db:
        line = json.loads(next(l for l in cli._recent_activities(db, uid, 3650) if '"hc"' in l))
    assert (line["pausa_manual_s"], line["pausa_auto_s"], line["pausa_s"]) == (300, 5, None)


def test_answer_asks_apps_to_reread(web_ctx):
    from web.sources import routes
    uid, cl = listo(web_ctx)
    expected = {"id": routes.RESCAN_ID, "dias": routes.RESCAN_DAYS}
    assert (routes.RESCAN_ID, routes.RESCAN_DAYS) == (1, 30)
    assert send(cl, body(act())).json()["releer"] == expected
    assert send(cl, {"fuente": "hc", "diagnostico": {"android": 34}}).json()["releer"] == expected
    assert send(cl, {"fuente": "hc"}).json()["releer"] == expected
