"""The sleep card: the builder (pure), the phone nights through /data.json and what a coach gets."""
from datetime import date, timedelta

import pytest

from dashboard.construir.sleep_card import sleep_card
from web.modelos import ConexionFuente, Noche, RestingHeartRate

TODAY = date(2026, 12, 23)


def day(back):
    return (TODAY - timedelta(days=back)).isoformat()


def sleep_row(back, seconds, stages=None):
    row = {"calendarDate": day(back), "sleepTimeSeconds": seconds}
    if stages:
        row.update(zip(("deepSleepSeconds", "lightSleepSeconds", "remSleepSeconds", "awakeSleepSeconds"), stages), phone_stages=True)
    return row


def resting(back, bpm):
    return {"calendarDate": day(back), "heartRate": {"restingValue": bpm}}


def nights(count, seconds=7 * 3600, start=1, stages=None):
    return [sleep_row(i, seconds, stages) for i in range(start, start + count)]


def rows_of(card):
    return {r["id"]: r for r in card["rows"]}


STAGES = (3600, 14400, 5400, 1800)


def test_night_of_today_with_everything():
    data = {"sleep": nights(7, stages=STAGES) + [sleep_row(0, 7 * 3600 + 20 * 60, STAGES)],
            "daily_summaries": [resting(i, 55) for i in range(8)],
            "hrv": [{"calendarDate": day(0), "lastNightAvg": 48.2, "baseline": {"balancedLow": 41, "balancedUpper": 55}}]}
    card = sleep_card(data, TODAY)
    assert card["missing"] is None and card["date"] == day(0) and card["back"] == 0 and "nights" not in card
    assert card["stages"] == {"deep": 60, "light": 240, "rem": 90, "awake": 30}
    assert [r["id"] for r in card["rows"]] == ["sleep", "deep", "rem", "awake", "resting_hr", "hrv"]
    rows = rows_of(card)
    assert rows["sleep"] == {"id": "sleep", "value": 440, "state": "normal", "warn": False, "good": False, "pos": 0.574,
                             "low": 375, "high": 465, "missing_nights": None, "show_missing": True}
    assert (rows["deep"]["low"], rows["deep"]["high"]) == (50, 70)            # the floor when the nights are all alike
    assert (rows["awake"]["low"], rows["awake"]["high"]) == (25, 35)
    assert (rows["resting_hr"]["low"], rows["resting_hr"]["high"]) == (53, 57)
    assert rows["hrv"] == {"id": "hrv", "value": 48, "state": "normal", "warn": False, "good": False, "pos": 0.505,
                           "low": 41, "high": 55, "missing_nights": None, "show_missing": True}


def test_spread_above_the_floor_is_the_standard_deviation():
    data = {"sleep": [sleep_row(i, 6 * 3600) for i in range(1, 8)], "daily_summaries": [resting(i, 50 if i % 2 else 60) for i in range(1, 9)]}
    data["sleep"].append(sleep_row(0, 6 * 3600))
    data["daily_summaries"].append(resting(0, 55))
    assert (rows_of(sleep_card(data, TODAY))["resting_hr"]["low"], rows_of(sleep_card(data, TODAY))["resting_hr"]["high"]) == (50, 60)


def test_latest_night_two_days_back():
    card = sleep_card({"sleep": nights(9, start=2)}, TODAY)
    assert card["back"] == 2 and card["date"] == day(2) and rows_of(card)["sleep"]["value"] == 420


def test_three_days_back_is_the_limit():
    assert sleep_card({"sleep": nights(3, start=3)}, TODAY)["back"] == 3
    old = {"sleep": nights(9, start=4), "daily_summaries": [resting(0, 55)], "hrv": []}
    assert sleep_card(old, TODAY) is None


def test_connection_without_any_night_asks_for_the_permission():
    assert sleep_card({"sleep": [], "hrv": [], "no_phone_nights": True}, TODAY) == {
        "missing": "permiso", "date": None, "back": None, "stages": None, "rows": [], "history": None}


def test_fewer_than_seven_previous_nights():
    data = {"sleep": nights(5) + [sleep_row(0, 3600)], "daily_summaries": [resting(0, 70)]}
    rows = rows_of(sleep_card(data, TODAY))
    assert rows["sleep"] == {"id": "sleep", "value": 60, "state": None, "warn": False, "good": False, "pos": None,
                             "low": None, "high": None, "missing_nights": 2, "show_missing": True}
    assert rows["resting_hr"]["missing_nights"] == 7


def test_missing_nights_sentence_shows_once_per_count():
    # latest night + 4 previous ones: 3 still missing for the sleep range (7 previous nights are needed, so the count is right)
    data = {"sleep": nights(4) + [sleep_row(0, 3600)], "daily_summaries": [resting(i, 55) for i in range(5)]}
    rows = rows_of(sleep_card(data, TODAY))
    assert rows["sleep"]["missing_nights"] == 3 and rows["resting_hr"]["missing_nights"] == 3
    assert rows["sleep"]["show_missing"] is True and rows["resting_hr"]["show_missing"] is False
    other = rows_of(sleep_card({"sleep": nights(4) + [sleep_row(0, 3600)], "daily_summaries": [resting(0, 55)]}, TODAY))
    assert other["sleep"]["show_missing"] is True and other["resting_hr"]["show_missing"] is True


@pytest.mark.parametrize("seconds,state,warn,good", [(7 * 3600 - 46 * 60, "low", True, False),
                                                     (7 * 3600 - 45 * 60, "normal", False, False),
                                                     (7 * 3600 + 45 * 60, "normal", False, False),
                                                     (7 * 3600 + 46 * 60, "high", False, True)])
def test_sleep_sides(seconds, state, warn, good):
    row = rows_of(sleep_card({"sleep": nights(7) + [sleep_row(0, seconds)]}, TODAY))["sleep"]
    assert (row["state"], row["warn"], row["good"]) == (state, warn, good)


@pytest.mark.parametrize("bpm,state,warn,good", [(60, "high", True, False), (50, "low", False, True)])
def test_resting_heart_rate_sides(bpm, state, warn, good):
    data = {"sleep": [sleep_row(0, 7 * 3600)], "daily_summaries": [resting(i, 55) for i in range(1, 8)] + [resting(0, bpm)]}
    row = rows_of(sleep_card(data, TODAY))["resting_hr"]
    assert (row["state"], row["warn"], row["good"]) == (state, warn, good)


BASE = {"balancedLow": 41, "balancedUpper": 55}


@pytest.mark.parametrize("value,state,pos,warn,good", [(34, "low", 0.167, True, False), (48, "normal", 0.5, False, False),
                                                       (62, "high", 0.833, False, True), (5, "low", 0.0, True, False),
                                                       (200, "high", 1.0, False, True)])
def test_hrv_state_and_position(value, state, pos, warn, good):
    card = sleep_card({"hrv": [{"calendarDate": day(0), "lastNightAvg": value, "baseline": BASE}]}, TODAY)
    assert card["rows"] == [{"id": "hrv", "value": value, "state": state, "warn": warn, "good": good, "pos": pos,
                             "low": 41, "high": 55, "missing_nights": None, "show_missing": True}]
    assert card["stages"] is None


def test_phone_hrv_without_range_counts_only_its_own_kind():
    def hrv(back, kind):
        return {"calendarDate": day(back), "lastNightAvg": 50, "phone_kind": kind}
    rows = [hrv(i, "sdnn") for i in (1, 2)] + [hrv(i, "rmssd") for i in (3, 4, 5)] + [hrv(0, "sdnn")]
    assert rows_of(sleep_card({"hrv": rows}, TODAY))["hrv"]["missing_nights"] == 5
    watch = sleep_card({"hrv": [{"calendarDate": day(0), "lastNightAvg": 48}]}, TODAY)
    assert rows_of(watch)["hrv"]["missing_nights"] is None


def test_without_hrv_or_stages_those_rows_are_absent():
    card = sleep_card({"sleep": nights(8) + [sleep_row(0, 7 * 3600)]}, TODAY)
    assert card["stages"] is None and [r["id"] for r in card["rows"]] == ["sleep"]
    assert set(card["history"]["days"]) == {"sleep"}


def test_stages_of_a_watch_night_are_ignored():
    """The tube package drops them: reading them would make a raw build differ from a packaged one."""
    row = {**sleep_row(0, 7 * 3600), "deepSleepSeconds": 3600, "remSleepSeconds": 3600}
    assert sleep_card({"sleep": [row]}, TODAY)["stages"] is None


def test_garmin_resting_value_wins_over_the_phone():
    data = {"sleep": [sleep_row(0, 3600)], "resting_phone": [resting(0, 70), resting(1, 64)],
            "daily_summaries": [resting(0, 55), resting(1, None)]}
    card = sleep_card(data, TODAY)
    assert rows_of(card)["resting_hr"]["value"] == 55
    assert card["history"]["days"]["resting_hr"][-2:] == [64, 55]


def test_history_keeps_gaps_for_a_year():
    data = {"sleep": [sleep_row(0, 8 * 3600, STAGES), sleep_row(2, 6 * 3600), sleep_row(364, 4 * 3600), sleep_row(365, 3600)]}
    history = sleep_card(data, TODAY)["history"]
    assert set(history) == {"end", "days"} and history["end"] == day(0)
    days = history["days"]
    assert len(days["sleep"]) == 365 and days["sleep"][-3:] == [360, None, 480] and days["sleep"][0] == 240
    assert days["light"][-1] == 240 and days["deep"][-3] is None and "hrv" not in days and "resting_hr" not in days


def test_data_json_follows_the_phone_nights_and_hides_them_from_a_coach(web_ctx):
    """The cached data.json must notice the new connection and then the first night."""
    from ayudas import nuevo
    from web import calculo
    from web.modelos import Usuario
    uid, client = nuevo(web_ctx)
    assert client.get("/data.json").json()["sleep_card"] is None

    def add(*rows):
        with web_ctx.sesiones() as db:
            db.add_all(rows)
            db.commit()
    add(ConexionFuente(usuario_id=uid, key_hash="x" * 64))
    assert client.get("/data.json").json()["sleep_card"]["missing"] == "permiso"
    today = date.fromisoformat(client.get("/data.json").json()["generado"][:10])
    add(Noche(usuario_id=uid, fecha=today, fuente="apple", dormido_s=26400, profundo_s=3600, ligero_s=16800, rem_s=6000,
              despierto_s=900, vfc_ms=48.0, vfc_tipo="sdnn"),
        Noche(usuario_id=uid, fecha=today - timedelta(days=100), fuente="apple", dormido_s=25200),
        RestingHeartRate(usuario_id=uid, fecha=today, bpm=57, fuente="apple"))
    card = client.get("/data.json").json()["sleep_card"]
    rows = rows_of(card)
    assert rows["sleep"]["value"] == 440 and rows["resting_hr"]["value"] == 57 and rows["hrv"]["missing_nights"] == 7
    assert card["stages"] == {"deep": 60, "light": 280, "rem": 100, "awake": 15}
    assert [n for n in card["history"]["days"]["sleep"] if n is not None] == [420, 440]
    with web_ctx.sesiones() as db:
        assert calculo.calcular(db, db.get(Usuario, uid), pref=f"/a/{uid}", editable=False)["sleep_card"] is None


def _row(metric, state, warn):
    return {"id": metric, "state": state, "warn": warn}


@pytest.mark.parametrize("rows,expected", [
    ([_row("sleep", "normal", False), _row("resting_hr", "normal", False), _row("hrv", "normal", False)], "good"),
    ([_row("sleep", "high", False), _row("resting_hr", "low", False), _row("hrv", "high", False)], "good"),       # beyond normal on the good side
    ([_row("sleep", "low", True), _row("resting_hr", "normal", False), _row("hrv", "normal", False)], "short"),
    ([_row("sleep", "normal", False), _row("resting_hr", "high", True), _row("hrv", "normal", False)], "tired"),
    ([_row("sleep", "normal", False), _row("resting_hr", "normal", False), _row("hrv", "low", True)], "tired"),
    ([_row("sleep", "low", True), _row("hrv", "low", True)], "strained"),
    ([_row("sleep", "normal", False), _row("resting_hr", "high", True), _row("hrv", "low", True)], "strained"),
    ([_row("sleep", None, False), _row("hrv", None, False)], None),                       # no range yet: no verdict
    ([_row("deep", "low", True)], None),                                                  # stages do not count
])
def test_verdict_reads_the_three_measures(rows, expected):
    from dashboard.construir.sleep_card import verdict
    assert verdict(rows) == expected


def test_the_card_carries_the_verdict():
    data = {"sleep": nights(7) + [sleep_row(0, 4 * 3600)], "daily_summaries": [resting(i, 55) for i in range(8)],
            "hrv": [{"calendarDate": day(0), "lastNightAvg": 48.2, "baseline": {"balancedLow": 41, "balancedUpper": 55}}]}
    assert sleep_card(data, TODAY)["verdict"] == "short"
    assert sleep_card({"sleep": nights(7) + [sleep_row(0, 7 * 3600)], "daily_summaries": [resting(i, 55) for i in range(8)]}, TODAY)["verdict"] == "good"
