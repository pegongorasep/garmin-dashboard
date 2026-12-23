"""dashboard/metricas/noches.py: nights and HRV range from phone sleep intervals."""
from datetime import date, datetime
from zoneinfo import ZoneInfo

from dashboard.metricas import noches, recuperacion

ZONE = "America/Mexico_City"


def at(text, zone=ZONE):
    """Epoch seconds of a local «MM-DD HH:MM» of 2026."""
    return datetime.strptime(f"2026-{text}", "%Y-%m-%d %H:%M").replace(tzinfo=ZoneInfo(zone)).timestamp()


def span(kind, start, end, app="watch"):
    return [kind, at(start), at(end), app]


def since(text="11-01 00:00", zone=ZONE):
    return datetime.fromtimestamp(at(text, zone), ZoneInfo(zone))


def build(intervals, samples=(), start=None):
    return noches.nights(intervals, list(samples), ZONE, start or since())


def test_night_crossing_midnight_with_stages():
    [n] = build([span("cama", "11-24 22:30", "11-25 07:00"), span("ligero", "11-24 23:00", "11-25 02:00"),
                 span("profundo", "11-25 02:00", "11-25 03:00"), span("rem", "11-25 03:00", "11-25 04:00"),
                 span("despierto", "11-25 04:00", "11-25 04:30"), span("ligero", "11-25 04:30", "11-25 06:00")])
    assert n == {"fecha": date(2026, 11, 25), "app": "watch", "vfc_ms": None, "dormido_s": int(6.5 * 3600), "ligero_s": int(4.5 * 3600),
                 "profundo_s": 3600, "rem_s": 3600, "despierto_s": 1800}


def test_one_app_per_night_and_overlaps_count_once():
    [n] = build([span("ligero", "11-24 23:00", "11-25 06:00"), span("ligero", "11-24 23:00", "11-25 06:00"),
                 span("dormido", "11-24 22:00", "11-25 05:00", "phone"), span("dormido", "11-24 23:00", "11-25 06:00", "phone"),
                 span("cama", "11-24 20:00", "11-25 09:00", "bed")])
    assert n["app"] == "phone" and n["dormido_s"] == 8 * 3600
    assert [n[k] for k in ("ligero_s", "profundo_s", "rem_s", "despierto_s")] == [None] * 4   # a session without stages


def test_unstaged_sample_over_stages_does_not_double_count():
    [n] = build([span("dormido", "11-24 23:00", "11-25 07:00"), span("ligero", "11-25 00:00", "11-25 06:00")])
    assert n["dormido_s"] == 8 * 3600 and n["ligero_s"] == 6 * 3600


def test_naps_are_ignored():
    assert build([span("ligero", "11-25 14:00", "11-25 15:30")]) == []
    [n] = build([span("ligero", "11-25 11:59", "11-25 12:30"), span("ligero", "11-25 18:00", "11-25 19:00")],
                start=since("11-24 00:00"))[:1]
    assert n["fecha"] == date(2026, 11, 25) and n["dormido_s"] == 31 * 60


def test_partial_window_is_not_recomputed():
    intervals = [span("ligero", "11-23 23:00", "11-24 06:00"), span("ligero", "11-24 23:00", "11-25 06:00")]
    assert [n["fecha"].day for n in build(intervals, start=since("11-23 18:00"))] == [24, 25]
    assert [n["fecha"].day for n in build(intervals, start=since("11-23 18:01"))] == [25]


def test_hrv_is_averaged_over_the_sleep_of_the_night():
    samples = [[at("11-24 22:30"), 100], [at("11-25 00:00"), 40], [at("11-25 05:00"), 45], [at("11-25 07:00"), 100]]
    [n] = build([span("ligero", "11-24 23:00", "11-25 06:00")], samples)
    assert n["vfc_ms"] == 42.5


def test_hrv_without_sleep_uses_the_night_hours():
    samples = [[at("11-24 21:59"), 100], [at("11-24 22:00"), 30], [at("11-25 07:59"), 40], [at("11-25 08:00"), 100]]
    [n] = build([], samples)
    assert n == {"fecha": date(2026, 11, 25), "app": None, "vfc_ms": 35, "dormido_s": None, "profundo_s": None, "ligero_s": None,
                 "rem_s": None, "despierto_s": None}


def test_dst_change_keeps_local_nights():
    zone = "America/New_York"   # clocks go back on 2026-11-01
    interval = ["ligero", at("10-31 23:30", zone), at("11-01 06:30", zone), "w"]
    [n] = noches.nights([interval], [], zone, since("10-31 18:00", zone))
    assert n["fecha"] == date(2026, 11, 1) and n["dormido_s"] == 8 * 3600
    assert noches.nights([["ligero", at("10-31 17:59", zone), at("10-31 19:00", zone), "w"]], [], zone, since("10-30 00:00", zone)) == []


def test_hrv_range():
    assert noches.hrv_range([50] * 6) is None and noches.hrv_range([50] * 6 + [None]) is None
    assert noches.hrv_range([44, 46, 48, 50, 52, 54, 56]) == {"balancedLow": 45.7, "balancedUpper": 54.3, "lowUpper": 41.4}


def test_signal_without_range_shows_only_the_value():
    day = date(2026, 11, 25)
    s = recuperacion.signal_hrv(day, [{"calendarDate": "2026-11-25", "lastNightAvg": 48.2}])
    assert s["estado"] == "ok" and s["hrv_baja"] is False and s["referencia"] is None
    assert s["texto"] == "HRV 48.2 ms"
