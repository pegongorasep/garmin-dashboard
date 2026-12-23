"""The «last night» card of Hoy (`data.json` key `anoche`): hours slept and HRV. Pure; rules in docs/PLAN_SUENO.md."""
from datetime import date, timedelta

from dashboard.metricas.noches import MIN_HRV_NIGHTS
from dashboard.metricas.recuperacion import _hmin

WINDOW_DAYS = 28
SLEEP_MARGIN_S = 45 * 60   # this far from the person's own average is below or above normal


def _state(value: float, low: float, high: float) -> str:
    return "bajo" if value < low else "alto" if value > high else "normal"


def _previous(rows: list, today: date, field: str) -> list[dict]:
    """Rows with data in the 28 nights before today."""
    first, last = (today - timedelta(days=WINDOW_DAYS)).isoformat(), today.isoformat()
    return [r for r in rows if first <= (r.get("calendarDate") or "") < last and r.get(field)]


def _sleep(rows: list, today: date) -> dict | None:
    seconds = next((r.get("sleepTimeSeconds") for r in rows if r.get("calendarDate") == today.isoformat()), None)
    if not seconds:
        return None
    previous = [r["sleepTimeSeconds"] for r in _previous(rows, today, "sleepTimeSeconds")]
    average = sum(previous) / len(previous) if len(previous) >= MIN_HRV_NIGHTS else None
    return {"texto": _hmin(seconds / 3600),
            "promedio": None if average is None else _hmin(average / 3600),
            "estado": None if average is None else _state(seconds, average - SLEEP_MARGIN_S, average + SLEEP_MARGIN_S)}


def _hrv(rows: list, today: date) -> dict | None:
    row = next((r for r in rows if r.get("calendarDate") == today.isoformat() and r.get("lastNightAvg") is not None), None)
    if row is None:
        return None
    value, base = row["lastNightAvg"], row.get("baseline") or {}
    low, high = base.get("balancedLow"), base.get("balancedUpper")
    out = {"valor": round(value), "bajo": None, "alto": None, "estado": None, "pos": None, "faltan": None}
    if low is None or high is None:
        # only phone nights (`phone_kind`) tell how many are left: a watch computes its own range on its own schedule
        kind = row.get("phone_kind")
        if kind:
            have = sum(1 for r in _previous(rows, today, "lastNightAvg") if r.get("phone_kind") == kind)
            out["faltan"] = max(MIN_HRV_NIGHTS - have, 1)
        return out
    state = _state(value, low, high)
    width = high - low
    # the bar has three equal parts: one range width below normal, normal, one range width above
    pos = min(max((value - (low - width)) / (3 * width), 0.0), 1.0) if width > 0 else {"bajo": 1 / 6, "normal": 0.5, "alto": 5 / 6}[state]
    return {**out, "bajo": round(low), "alto": round(high), "estado": state, "pos": round(pos, 3)}


def last_night(data: dict, today: date) -> dict | None:
    """The card, or None when there is nothing to show. `data["no_phone_nights"]`: a Health connection with no night yet."""
    sleep, hrv = _sleep(data.get("sleep") or [], today), _hrv(data.get("hrv") or [], today)
    if sleep is None and hrv is None:
        return {"sueno": None, "hrv": None, "falta": "permiso"} if data.get("no_phone_nights") else None
    return {"sueno": sleep, "hrv": hrv, "falta": None}
