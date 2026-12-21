"""Sources F2: one dedupe rule for every automatic source."""
from datetime import datetime, timedelta

from ayudas import listo
from web.modelos import ActividadManual, DatoGarmin
from web.sources import dedupe

START = datetime(2026, 11, 25, 13, 0)   # UTC; 07:00 in Mexico City


def add(db, uid, origin, minutes=30, offset=0, hr=None, sid=None, zone="America/Mexico_City"):
    a = START + timedelta(minutes=offset)
    row = ActividadManual(usuario_id=uid, fecha=a.date(), tipo="correr", distancia_m=5000, duracion_s=minutes * 60, origen=origin,
                          source_id=sid or f"{origin}{offset}{minutes}", inicio=a, fin=a + timedelta(minutes=minutes), fc_prom=hr, zona=zone)
    db.add(row)
    db.commit()
    return row.id


def hidden(db, *ids):
    return [db.get(ActividadManual, i).oculta for i in ids]


def run(ctx, uid):
    with ctx.sesiones() as db:
        dedupe.hide_duplicates(db, uid)


def test_garmin_beats_hc(web_ctx):
    uid, _ = listo(web_ctx)
    with web_ctx.sesiones() as db:
        db.add(DatoGarmin(usuario_id=uid, tipo="actividad", clave="g", contenido={"startTimeLocal": "2026-11-25T07:00:00", "duration": 1800}))
        a = add(db, uid, "hc", hr=150)
        db.commit()
        dedupe.hide_duplicates(db, uid)
        assert hidden(db, a) == [True]


def test_hr_wins_over_app(web_ctx):
    uid, _ = listo(web_ctx)
    with web_ctx.sesiones() as db:
        a, b = add(db, uid, "hc", hr=150), add(db, uid, "app", offset=2)
        dedupe.hide_duplicates(db, uid)
        assert hidden(db, a, b) == [False, True]


def test_app_loses_to_hc_without_hr_and_apple_ties(web_ctx):
    uid, _ = listo(web_ctx)
    with web_ctx.sesiones() as db:
        a, b = add(db, uid, "app"), add(db, uid, "hc", offset=1)
        dedupe.hide_duplicates(db, uid)
        assert hidden(db, a, b) == [True, False]
    uid2, _ = listo(web_ctx, "b@x.com")
    with web_ctx.sesiones() as db:
        h, p = add(db, uid2, "hc"), add(db, uid2, "apple")
        dedupe.hide_duplicates(db, uid2)
        assert hidden(db, h, p) == [False, True]   # tie: earliest id
        q = add(db, uid2, "apple", offset=1, sid="z", hr=140)
        dedupe.hide_duplicates(db, uid2)
        assert hidden(db, h, p, q) == [True, True, False]   # the one with HR wins


def test_same_origin_two_apps_and_hand_rows_untouched(web_ctx):
    """Two apps writing the same run to Apple Health (Workout app + adidas Running): one row stays; hand-typed rows are never touched."""
    uid, _ = listo(web_ctx)
    with web_ctx.sesiones() as db:
        a, b, m = add(db, uid, "apple"), add(db, uid, "apple", offset=1, hr=150), add(db, uid, "mano")
        dedupe.hide_duplicates(db, uid)
        assert hidden(db, a, b, m) == [True, False, False]
        c, d = add(db, uid, "hc", offset=200), add(db, uid, "hc", offset=240)   # two separate runs the same day
        dedupe.hide_duplicates(db, uid)
        assert hidden(db, c, d) == [False, False]


def test_short_inside_long_counts_and_small_overlap_does_not(web_ctx):
    uid, _ = listo(web_ctx)
    with web_ctx.sesiones() as db:
        long_run, short = add(db, uid, "hc", minutes=60, hr=150), add(db, uid, "app", minutes=10, offset=20)
        far = add(db, uid, "app", minutes=30, offset=50)   # 10 of its 30 minutes inside the run
        dedupe.hide_duplicates(db, uid)
        assert hidden(db, long_run, short, far) == [False, True, False]


def test_unhide_when_winner_is_deleted(web_ctx):
    uid, _ = listo(web_ctx)
    with web_ctx.sesiones() as db:
        a, b = add(db, uid, "hc", hr=150), add(db, uid, "app")
        dedupe.hide_duplicates(db, uid)
        assert hidden(db, b) == [True]
        db.delete(db.get(ActividadManual, a))
        db.commit()
        dedupe.hide_duplicates(db, uid)
        assert hidden(db, b) == [False]
