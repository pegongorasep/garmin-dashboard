"""Sleep nights and HRV from phone sources. Pure: no I/O, no clock. Rules in docs/PLAN_SUENO.md."""
from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from statistics import mean, stdev
from zoneinfo import ZoneInfo

ASLEEP = ("ligero", "profundo", "rem", "dormido")
STAGES = ("ligero", "profundo", "rem", "despierto")   # an app that sends none of these sent no stages
EVENING_HOUR, NOON_HOUR = 18, 12                       # a sleep interval starting in between is a nap
HRV_FROM_HOUR, HRV_TO_HOUR = 22, 8                     # HRV window of a night without sleep
MIN_HRV_NIGHTS = 7


def _night_of(local: datetime) -> date | None:
    """The night an interval starting at `local` belongs to; None for naps."""
    if local.hour >= EVENING_HOUR:
        return local.date() + timedelta(days=1)
    return local.date() if local.hour < NOON_HOUR else None


def _hrv_night_of(local: datetime) -> date | None:
    if local.hour >= HRV_FROM_HOUR:
        return local.date() + timedelta(days=1)
    return local.date() if local.hour < HRV_TO_HOUR else None


def _union(spans: list) -> list:
    """Overlapping or touching (start, end) spans merged."""
    merged: list = []
    for start, end in sorted(spans):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return merged


def _seconds(spans: list) -> float:
    return sum(end - start for start, end in _union(spans))


def _totals(by_kind: dict) -> dict:
    """Seconds asleep and per stage of one app in one night; overlapping samples count once."""
    staged = [s for k in ("ligero", "profundo", "rem") for s in by_kind.get(k, [])]
    plain = by_kind.get("dormido", [])
    unstaged = _seconds(staged + plain) - _seconds(staged)   # «dormido» only where no stage covers it
    asleep = sum(_seconds(by_kind.get(k, [])) for k in ("ligero", "profundo", "rem")) + unstaged
    has_stages = any(by_kind.get(k) for k in STAGES)
    return {"dormido_s": round(asleep) if asleep else None,
            **{f"{k}_s": round(_seconds(by_kind.get(k, []))) if has_stages and asleep else None for k in STAGES}}


def nights(intervals: list, hrv_samples: list, zone: str, since: datetime) -> list[dict]:
    """One dict per night that can be computed completely from what was read since `since` (aware datetime).

    `intervals`: [kind, start, end, app] and `hrv_samples`: [instant, ms], both in epoch seconds. Each result has
    fecha, dormido_s, profundo_s, ligero_s, rem_s, despierto_s, vfc_ms and app (the one app used; None without sleep)."""
    tz = ZoneInfo(zone)

    def local(instant):
        return datetime.fromtimestamp(instant, timezone.utc).astimezone(tz)

    def complete(night: date) -> bool:
        return datetime.combine(night - timedelta(days=1), time(EVENING_HOUR), tz) >= since

    sleep: dict = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))   # night -> app -> kind -> spans
    for kind, start, end, app in intervals:
        night = _night_of(local(start))
        if night is not None and end > start:
            sleep[night][app or ""][kind].append((start, end))
    samples: dict = defaultdict(list)   # local date -> (instant, ms): a night only looks at its own two days
    for instant, ms in hrv_samples:
        samples[local(instant).date()].append((instant, ms))

    chosen: dict = {}   # night -> (app, totals, first asleep start, last asleep end)
    for night, apps in sleep.items():
        best = None
        for app in sorted(apps):
            totals = _totals(apps[app])
            if totals["dormido_s"] and (best is None or totals["dormido_s"] > best[1]["dormido_s"]):
                asleep = [s for k in ASLEEP for s in apps[app].get(k, [])]
                best = (app, totals, min(a for a, _ in asleep), max(b for _, b in asleep))
        if best:
            chosen[night] = best
    dates = set(chosen) | {n for rows in samples.values() for instant, _ in rows if (n := _hrv_night_of(local(instant)))}

    out = []
    for night in sorted(dates):
        if not complete(night):
            continue
        app, totals, first, last = chosen.get(night, (None, {}, None, None))
        nearby = samples.get(night - timedelta(days=1), []) + samples.get(night, [])
        if app is None:
            values = [ms for instant, ms in nearby if _hrv_night_of(local(instant)) == night]
        else:
            values = [ms for instant, ms in nearby if first <= instant <= last]
        row = {"fecha": night, "app": app or None, "vfc_ms": round(mean(values), 1) if values else None,
               **{k: totals.get(k) for k in ("dormido_s", "profundo_s", "ligero_s", "rem_s", "despierto_s")}}
        if row["dormido_s"] is not None or row["vfc_ms"] is not None:
            out.append(row)
    return out


def hrv_range(previous_values: list) -> dict | None:
    """The person's own HRV range, with the keys of Garmin's baseline; None with fewer than 7 nights.

    Normal is mean ± 1 standard deviation. `lowUpper` (below it the day light goes straight to red) is mean - 2 SD."""
    values = [v for v in previous_values if v is not None]
    if len(values) < MIN_HRV_NIGHTS:
        return None
    middle, spread = mean(values), stdev(values)
    return {"balancedLow": round(middle - spread, 1), "balancedUpper": round(middle + spread, 1),
            "lowUpper": round(middle - 2 * spread, 1)}
