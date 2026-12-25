"""The «Sleep and recovery» card (`data.json` key `sleep_card`): the latest night against the person's own ranges, plus history.
Pure; rules in docs/PLAN_SUENO_TARJETA.md."""
from datetime import date, timedelta
from statistics import mean, pstdev

from dashboard.metricas.noches import MIN_HRV_NIGHTS

MAX_NIGHTS_BACK = 3        # an older night is not shown
RANGE_DAYS = 28            # a night is compared with the nights of the 28 days before it
SLEEP_MARGIN_MIN = 45      # this far from the person's own average is below or above normal
SPREAD_FLOORS = {"deep": 10, "rem": 10, "awake": 5, "resting_hr": 2}   # smallest half width of a range (minutes, bpm)
ROW_IDS = ("sleep", "deep", "rem", "awake", "resting_hr", "hrv")
HIGH_IS_WORSE = ("awake", "resting_hr")                                # for the rest, low is the worrying side
STAGE_FIELDS = {"deep": "deepSleepSeconds", "light": "lightSleepSeconds", "rem": "remSleepSeconds", "awake": "awakeSleepSeconds"}
HISTORY_DAYS = 365


def _by_day(rows: list, value_of) -> dict:
    """{ISO date: value} for the rows where `value_of` finds one."""
    return {r["calendarDate"]: value for r in rows if r.get("calendarDate") and (value := value_of(r)) is not None}


def _has_stages(row: dict) -> bool:
    """Only phone nights (`phone_stages`): the tube package carries no stages, and a build from raw data must match it."""
    return row.get("phone_stages") is True and any(row.get(STAGE_FIELDS[k]) is not None for k in ("deep", "light", "rem"))


def _resting(row: dict):
    return (row.get("heartRate") or {}).get("restingValue")


def _series(data: dict) -> dict:
    """Every metric as {ISO date: value}, unrounded: sleep and stages in minutes, resting heart rate in bpm, HRV in ms."""
    sleep = data.get("sleep") or []
    series = {"sleep": _by_day(sleep, lambda r: r["sleepTimeSeconds"] / 60 if r.get("sleepTimeSeconds") else None)}
    for key, field in STAGE_FIELDS.items():
        series[key] = _by_day(sleep, lambda r: (r.get(field) or 0) / 60 if _has_stages(r) else None)
    # a date with both keeps Garmin's: it goes last
    series["resting_hr"] = {**_by_day(data.get("resting_phone") or [], _resting), **_by_day(data.get("daily_summaries") or [], _resting)}
    series["hrv"] = _by_day(data.get("hrv") or [], lambda r: r.get("lastNightAvg"))
    return series


def _previous_days(day: date) -> list[str]:
    return [(day - timedelta(days=i)).isoformat() for i in range(1, RANGE_DAYS + 1)]


def _own_range(metric: str, values: dict, day: date) -> tuple[float | None, float | None, int | None]:
    """(low, high, nights still missing) from the person's own previous nights."""
    previous = [values[d] for d in _previous_days(day) if d in values]
    if len(previous) < MIN_HRV_NIGHTS:
        return None, None, max(MIN_HRV_NIGHTS - len(previous), 1)
    middle = mean(previous)
    spread = SLEEP_MARGIN_MIN if metric == "sleep" else max(pstdev(previous), SPREAD_FLOORS[metric])
    return middle - spread, middle + spread, None


def _hrv_range(rows: list, day: date) -> tuple[float | None, float | None, int | None]:
    """HRV uses the range that comes with the night (Garmin's, or the one computed for phone nights)."""
    by_day = _by_day(rows, lambda r: r if r.get("lastNightAvg") is not None else None)
    row = by_day[day.isoformat()]
    base = row.get("baseline") or {}
    low, high = base.get("balancedLow"), base.get("balancedUpper")
    if low is not None and high is not None:
        return low, high, None
    # only phone nights (`phone_kind`) tell how many are left: a watch computes its own range on its own schedule
    kind = row.get("phone_kind")
    if not kind:
        return None, None, None
    have = sum(1 for d in _previous_days(day) if d in by_day and by_day[d].get("phone_kind") == kind)
    return None, None, max(MIN_HRV_NIGHTS - have, 1)


def _row(metric: str, value: float, low: float | None, high: float | None, missing: int | None) -> dict:
    state = pos = None
    if low is not None and high is not None:
        state = "low" if value < low else "high" if value > high else "normal"
        width = high - low
        # the bar has three equal zones: one range width below normal, normal, one range width above
        pos = min(max((value - (low - width)) / (3 * width), 0.0), 1.0) if width > 0 else {"low": 1 / 6, "normal": 0.5, "high": 5 / 6}[state]
        pos = round(pos, 3)
    worse = "high" if metric in HIGH_IS_WORSE else "low"
    outside = state in ("low", "high")
    return {"id": metric, "value": round(value), "state": state, "warn": state == worse, "good": outside and state != worse,
            "pos": pos, "low": None if low is None else round(low), "high": None if high is None else round(high),
            "missing_nights": missing, "show_missing": True}


def _show_missing_once(rows: list) -> None:
    """The card's measures with the same «N nights missing» sentence say it once: the later ones get `show_missing` False."""
    said = set()
    for row in rows:
        if row["id"] not in SUMMARY_ROWS or row["missing_nights"] is None:
            continue
        row["show_missing"] = row["missing_nights"] not in said
        said.add(row["missing_nights"])


SUMMARY_ROWS = ("sleep", "resting_hr", "hrv")   # the values the one-line card shows
VERDICT_ROWS = ("sleep", "resting_hr", "hrv")   # the three measures the one-sentence verdict reads


def verdict(rows: list) -> str | None:
    """The one-sentence reading of the night, from the three measures against the person's own ranges: «good» (nothing worrying),
    «short» (only the sleep is low), «tired» (the body did not recover: HRV low or resting heart rate high, sleep fine),
    «strained» (two or more worrying). None while no measure has its range yet. The words live in the catalogue (`sitio.sueno.v.*`)."""
    seen = [r for r in rows if r["id"] in VERDICT_ROWS and r["state"] is not None]
    if not seen:
        return None
    worrying = [r["id"] for r in seen if r["warn"]]
    if len(worrying) >= 2:
        return "strained"
    if worrying:
        return "short" if worrying[0] == "sleep" else "tired"
    return "good"


def _days(series: dict, today: date) -> dict:
    dates = [(today - timedelta(days=i)).isoformat() for i in range(HISTORY_DAYS - 1, -1, -1)]
    out = {metric: [round(values[d]) if d in values else None for d in dates] for metric, values in series.items()}
    return {metric: points for metric, points in out.items() if any(p is not None for p in points)}


def sleep_card(data: dict, today: date) -> dict | None:
    """The card, or None when there is nothing to show. `data["no_phone_nights"]`: a Health connection with no night yet."""
    series = _series(data)
    recent = [today - timedelta(days=i) for i in range(MAX_NIGHTS_BACK + 1)]
    day = next((d for d in recent if d.isoformat() in series["sleep"] or d.isoformat() in series["hrv"]), None)
    if day is None:
        if not data.get("no_phone_nights"):
            return None
        return {"missing": "permiso", "date": None, "back": None, "stages": None, "rows": [], "history": None}
    key = day.isoformat()
    rows = []
    for metric in ROW_IDS:
        if key in series[metric]:
            found = _hrv_range(data.get("hrv") or [], day) if metric == "hrv" else _own_range(metric, series[metric], day)
            rows.append(_row(metric, series[metric][key], *found))
    _show_missing_once(rows)
    stages = {k: round(series[k][key]) for k in STAGE_FIELDS} if key in series["deep"] else None
    return {"missing": None, "date": key, "back": (today - day).days, "verdict": verdict(rows), "stages": stages, "rows": rows,
            "history": {"end": today.isoformat(), "days": _days(series, today)}}
