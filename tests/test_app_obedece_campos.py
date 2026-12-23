"""Raw type, pause list and extras of a phone activity (docs/PLAN_APP_OBEDECE.md phase 1)."""
import json

from ayudas import listo
from web import cli

from test_web_sources import act, body, rows, send   # noqa: F401

GOOD = {"tipo_origen": 37, "pausas": [["manual", 100, 160], ["auto", 600, 605.5]],
        "extras": {"HKElevationAscended": [12.5, "m"], "HKIndoorWorkout": True, "x": 3, "note": "ok"}}


def test_valid_values_are_stored(web_ctx):
    uid, cl = listo(web_ctx)
    assert send(cl, body(act(**GOOD))).status_code == 200
    (a,) = rows(web_ctx)
    assert a.tipo_origen == 37
    assert a.pausas == [["manual", 100, 160], ["auto", 600, 606]]
    assert a.extras == GOOD["extras"]


def test_an_invalid_raw_field_is_dropped_and_the_activity_still_arrives(web_ctx):
    """These fields are extra facts: a bug in how an app fills one must never block that person's uploads."""
    uid, cl = listo(web_ctx)
    bad = {
        "tipo_origen": [{"tipo_origen": "x"}, {"tipo_origen": True}, {"tipo_origen": 1.5}, {"tipo_origen": -2},
                        {"tipo_origen": 100001}],
        "pausas": [{"pausas": "x"}, {"pausas": [["manual", 1, 2]] * 201}, {"pausas": [["otra", 1, 2]]}, {"pausas": [["manual", 1]]},
                   {"pausas": [["manual", "1", 2]]}, {"pausas": [["manual", 5, 5]]}, {"pausas": [["manual", -1, 5]]},
                   {"pausas": [["manual", 10, 1803]]}, {"pausas": [{"a": 1}]}, {"pausas": [["manual", True, 5]]}],
        "extras": [{"extras": []}, {"extras": {f"k{i}": 1 for i in range(21)}}, {"extras": {"k" * 61: 1}}, {"extras": {"": 1}},
                   {"extras": {"a": "x" * 41}}, {"extras": {"a": [1]}}, {"extras": {"a": [1, "x" * 13]}},
                   {"extras": {"a": [1, 2]}}, {"extras": {"a": {"b": 1}}}, {"extras": {"a": None}}, {"extras": {"a": [True, "m"]}}],
    }
    n = 0
    for field, cases in bad.items():
        for kw in cases:
            n += 1
            r = send(cl, body(act(f"bad{n}", **kw)))
            assert r.status_code == 200, kw
    stored = rows(web_ctx)
    assert len(stored) == n
    assert all(a.tipo_origen is None and a.pausas is None and a.extras is None for a in stored)
    assert send(cl, body(act(pausas=[["pausa", 0, 1802]], extras={f"k{i}": 1 for i in range(20)}, tipo_origen=-1))).status_code == 200
    assert send(cl, body(act("e", pausas=[], extras={}))).status_code == 200


def test_old_payload_without_the_fields_is_accepted(web_ctx):
    uid, cl = listo(web_ctx)
    assert send(cl, body(act())).status_code == 200
    (a,) = rows(web_ctx)
    assert (a.tipo_origen, a.pausas, a.extras) == (None, None, None)
    assert send(cl, body(act(tipo_origen=None, pausas=None, extras=None, id="n"))).status_code == 200


def test_reupload_without_the_fields_keeps_them(web_ctx):
    uid, cl = listo(web_ctx)
    send(cl, body(act(**GOOD)))
    r = send(cl, body(act()))
    assert r.json()["iguales"] == 1
    (a,) = rows(web_ctx)
    assert (a.tipo_origen, a.pausas, a.extras) == (37, [["manual", 100, 160], ["auto", 600, 606]], GOOD["extras"])
    r = send(cl, body(act(tipo_origen=8)))   # a new reading of one field updates only that one
    assert r.json()["actualizadas"] == 1
    assert rows(web_ctx)[0].tipo_origen == 8 and rows(web_ctx)[0].extras == GOOD["extras"]


def test_recent_activities_shows_them(web_ctx):
    uid, cl = listo(web_ctx)
    send(cl, body(act(**GOOD)))
    with web_ctx.sesiones() as db:
        line = json.loads(next(l for l in cli._recent_activities(db, uid, 3650) if '"hc"' in l))
    assert line["tipo_origen"] == 37 and line["pausas"] == 2
    assert line["extras"] == ["HKElevationAscended", "HKIndoorWorkout", "note", "x"]
