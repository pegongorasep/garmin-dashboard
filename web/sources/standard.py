"""The standard activity upload from the phone apps: pure validation, no I/O. Raises `SourceError` with a short code."""
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from .. import manual
from . import pauses

SOURCES = ("hc", "apple")
MAX_ACTIVITIES = 200
MAX_SAMPLES = 20_000
MAX_DELETED = 1000
MAX_RESTING = 400
MAX_DURATION_S = 24 * 3600
MIN_BPM, MAX_BPM = 25, 250
MAX_ID = 128
MAX_APP = 100
DISTANCE_REQUIRED = ("correr", "caminar")
MAX_DIAG_KEYS = 30
MAX_DIAG_TEXT = 100
MAX_DIAG_LIST = 20
MAX_DIAG_BYTES = 4096
SLEEP_KINDS = ("cama", "despierto", "ligero", "profundo", "rem", "dormido")
HRV_KINDS = ("sdnn", "rmssd")
MAX_SLEEP_INTERVALS = 6000
MAX_HRV_SAMPLES = 6000
MAX_SLEEP_APP = 80
MAX_HRV_MS = 1000
MIN_EPOCH = 946_684_800   # 2000-01-01
PAUSE_FIELDS = ("pausa_manual_s", "pausa_auto_s", "pausa_s")
MAX_RAW_TYPE = 100_000
PAUSE_KINDS = ("manual", "auto", "pausa")
MAX_PAUSE_LIST = 200
MAX_EXTRAS = 20
MAX_EXTRA_KEY = 60
MAX_EXTRA_TEXT = 40
MAX_EXTRA_UNIT = 12


class SourceError(ValueError):
    """The upload is invalid; `str(e)` is a short code (`fuente`, `tipo`, `fecha`...)."""


def _instant(value) -> datetime:
    """ISO 8601 with offset (or «Z») to an aware datetime."""
    if not isinstance(value, str):
        raise SourceError("fecha")
    try:
        d = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        raise SourceError("fecha") from None
    if d.tzinfo is None:
        raise SourceError("fecha")
    return d


def _number(value, code: str, nullable=True):
    if value is None and nullable:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value or abs(value) == float("inf"):
        raise SourceError(code)
    return value


def _bpm(value, code: str) -> int | None:
    n = _number(value, code)
    if n is None:
        return None
    if not MIN_BPM <= n <= MAX_BPM:
        raise SourceError(code)
    return round(n)


def _pauses(d, span: float) -> dict:
    """The optional pause fields (seconds >= 0, null or absent = unknown); together they cannot exceed the total."""
    out = {}
    for k in PAUSE_FIELDS:
        n = _number(d.get(k), "pausa")
        if n is not None and n < 0:
            raise SourceError("pausa")
        out[k] = None if n is None else round(n)
    if sum(v or 0 for v in out.values()) > span + pauses.TOLERANCE_S:
        raise SourceError("pausa")
    return out


def _or_none(check, *args):
    try:
        return check(*args)
    except SourceError:
        return None


def _raw_type(value) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or not -1 <= value <= MAX_RAW_TYPE:
        raise SourceError("tipo_origen")
    return value


def _pause_list(raw, span: float) -> list | None:
    """`[[kind, from_s, to_s]]`, at most 200, inside the workout (+2 s); rounded to whole seconds."""
    if raw is None:
        return None
    if not isinstance(raw, list) or len(raw) > MAX_PAUSE_LIST:
        raise SourceError("pausas")
    out = []
    for p in raw:
        if not isinstance(p, (list, tuple)) or len(p) != 3 or p[0] not in PAUSE_KINDS:
            raise SourceError("pausas")
        start, end = _number(p[1], "pausas", nullable=False), _number(p[2], "pausas", nullable=False)
        if not 0 <= start < end <= span + pauses.TOLERANCE_S:
            raise SourceError("pausas")
        out.append([p[0], round(start), round(end)])
    return out


def _extra_value(v) -> bool:
    if isinstance(v, bool):
        return True
    if isinstance(v, (int, float)):
        return v == v and abs(v) != float("inf")
    if isinstance(v, str):
        return len(v) <= MAX_EXTRA_TEXT
    if isinstance(v, list):
        return (len(v) == 2 and not isinstance(v[0], bool) and isinstance(v[0], (int, float)) and v[0] == v[0]
                and abs(v[0]) != float("inf") and isinstance(v[1], str) and len(v[1]) <= MAX_EXTRA_UNIT)
    return False


def _extras(raw) -> dict | None:
    """Workout metadata the server asked for: at most 20 keys, value = number | bool | short text | [number, unit]."""
    if raw is None:
        return None
    if not isinstance(raw, dict) or len(raw) > MAX_EXTRAS:
        raise SourceError("extras")
    for k, v in raw.items():
        if not isinstance(k, str) or not 0 < len(k) <= MAX_EXTRA_KEY or not _extra_value(v):
            raise SourceError("extras")
    return dict(raw)


def _samples(raw, duration_s: float) -> list | None:
    if raw is None:
        return None
    if not isinstance(raw, list) or len(raw) > MAX_SAMPLES:
        raise SourceError("fc")
    out = []
    for p in raw:
        if not isinstance(p, (list, tuple)) or len(p) != 2:
            raise SourceError("fc")
        t, b = _number(p[0], "fc", nullable=False), _bpm(p[1], "fc")
        if b is None or not 0 <= t <= duration_s + 60:
            raise SourceError("fc")
        out.append([round(t), b])
    return out


def _offset_zone(start: datetime) -> str | None:
    """A fixed-offset IANA name («Etc/GMT+6» is UTC-6) for a whole-hour offset; None otherwise."""
    minutes = round(start.utcoffset().total_seconds() / 60)
    if minutes % 60:
        return None
    hours = minutes // 60
    return "UTC" if hours == 0 else f"Etc/GMT{-hours:+d}" if -12 <= hours <= 14 else None


def activity(d, now_utc: datetime) -> dict:
    """One activity, validated: id, inicio/fin (UTC naive), fecha (local), tipo, distancia_m, duracion_s (the counted time), pausa_manual_s, pausa_auto_s, pausa_s, tipo_origen, pausas, extras, app, fc_prom, fc_max, fc."""
    if not isinstance(d, dict):
        raise SourceError("actividad")
    sid = d.get("id")
    if not isinstance(sid, str) or not sid.strip() or len(sid) > MAX_ID:
        raise SourceError("id")
    start, end = _instant(d.get("inicio")), _instant(d.get("fin"))
    span = (end - start).total_seconds()
    start_utc = start.astimezone(timezone.utc).replace(tzinfo=None)
    if start.year < 2000 or span <= 0 or span > MAX_DURATION_S or start_utc > now_utc + timedelta(days=1):
        raise SourceError("fecha")
    zone = d.get("zona")
    if zone is None:
        local_date = start.date()   # in its own offset
    else:
        try:
            local_date = start.astimezone(ZoneInfo(zone)).date()
        except Exception:   # noqa: BLE001 - unknown, empty or non-string zone
            raise SourceError("zona") from None
    zone_name = zone if zone is not None else _offset_zone(start)
    kind = d.get("tipo")
    if kind not in manual.TIPOS:
        raise SourceError("tipo")
    distance = _number(d.get("distancia_m"), "distancia")
    if distance is not None and (distance < 0 or distance > manual.MAX_DISTANCIA_M):
        raise SourceError("distancia")
    if kind in DISTANCE_REQUIRED and not distance:
        raise SourceError("distancia")
    if manual.TIPOS[kind]["unidad"] == "oculta" or not distance:
        distance = None
    duration = _number(d.get("duracion_s"), "duracion", nullable=False)
    if not 0 < duration <= min(span, MAX_DURATION_S) + 1:
        raise SourceError("duracion")
    app = d.get("app")
    if app is not None and (not isinstance(app, str) or len(app) > MAX_APP):
        raise SourceError("app")
    samples = _samples(d.get("fc"), span)
    paused = _pauses(d, span)
    # Extra facts: a malformed one is dropped, never a reason to reject the upload (a bug in an app would block that person).
    raw_type = _or_none(_raw_type, d.get("tipo_origen"))
    pause_list = _or_none(_pause_list, d.get("pausas"), span)
    extras = _or_none(_extras, d.get("extras"))
    counted = pauses.counted_seconds(span, duration, paused["pausa_manual_s"], paused["pausa_auto_s"], paused["pausa_s"])
    return {"id": sid.strip(), "inicio": start_utc, "fin": end.astimezone(timezone.utc).replace(tzinfo=None), "fecha": local_date,
            "tipo": kind, "distancia_m": None if distance is None else round(distance), "duracion_s": counted, "app": app,
            "fc_prom": _bpm(d.get("fc_prom"), "fc"), "fc_max": _bpm(d.get("fc_max"), "fc"), "fc": samples, "zona": zone_name, **paused,
            "tipo_origen": raw_type, "pausas": pause_list, "extras": extras}


def resting(raw) -> list[dict]:
    if raw is None:
        return []
    if not isinstance(raw, list) or len(raw) > MAX_RESTING:
        raise SourceError("reposo")
    out = []
    for r in raw:
        if not isinstance(r, dict):
            raise SourceError("reposo")
        try:
            day = date.fromisoformat(str(r.get("fecha")))
        except ValueError:
            raise SourceError("reposo") from None
        bpm = _bpm(r.get("bpm"), "reposo")
        if bpm is None or day.year < 2000:
            raise SourceError("reposo")
        out.append({"fecha": day, "bpm": bpm})
    return out


def _scalar(v):
    if isinstance(v, bool) or v is None or isinstance(v, (int, float)):
        return v
    if isinstance(v, str):
        return v[:MAX_DIAG_TEXT]
    return ...


def diagnostic(raw) -> dict | None:
    """Keep only short keys with scalar or short-list-of-scalar values; None if nothing is left or it is too big."""
    if not isinstance(raw, dict):
        return None
    out = {}
    for k, v in raw.items():
        if len(out) >= MAX_DIAG_KEYS:
            break
        if not isinstance(k, str) or not 0 < len(k) <= 40:
            continue
        if isinstance(v, list):
            items = [_scalar(x) for x in v[:MAX_DIAG_LIST]]
            if any(x is ... for x in items):
                continue
            out[k] = items
        elif (s := _scalar(v)) is not ...:
            out[k] = s
    import json
    if not out or len(json.dumps(out)) > MAX_DIAG_BYTES:
        return None
    return out


def upload(body, now_utc: datetime) -> dict:
    """The whole body: {fuente, actividades, borradas, reposo, diagnostico}, validated."""
    if not isinstance(body, dict):
        raise SourceError("cuerpo")
    source = body.get("fuente")
    if source not in SOURCES:
        raise SourceError("fuente")
    acts = body.get("actividades") or []
    if not isinstance(acts, list) or len(acts) > MAX_ACTIVITIES:
        raise SourceError("actividades")
    deleted = body.get("borradas") or []
    if not isinstance(deleted, list) or len(deleted) > MAX_DELETED or any(not isinstance(x, str) or not 0 < len(x) <= MAX_ID for x in deleted):
        raise SourceError("borradas")
    return {"fuente": source, "actividades": [activity(a, now_utc) for a in acts], "borradas": deleted,
            "reposo": resting(body.get("reposo")), "diagnostico": diagnostic(body.get("diagnostico"))}


def _epoch(value, code: str, latest: float) -> float:
    n = _number(value, code, nullable=False)
    if not MIN_EPOCH <= n <= latest:
        raise SourceError(code)
    return n


def _sleep_intervals(raw, latest: float) -> list:
    if raw is None:
        return []
    if not isinstance(raw, list) or len(raw) > MAX_SLEEP_INTERVALS:
        raise SourceError("sueno")
    out = []
    for r in raw:
        if not isinstance(r, list) or len(r) != 4 or r[0] not in SLEEP_KINDS:
            raise SourceError("sueno")
        kind, app = r[0], r[3]
        start, end = _epoch(r[1], "sueno", latest), _epoch(r[2], "sueno", latest)
        if not 0 <= end - start <= MAX_DURATION_S or (app is not None and (not isinstance(app, str) or len(app) > MAX_SLEEP_APP)):
            raise SourceError("sueno")
        if end > start:   # phones do write empty samples: skip them instead of rejecting the whole batch
            out.append((kind, start, end, app))
    return out


def _hrv_samples(raw, latest: float) -> list:
    if raw is None:
        return []
    if not isinstance(raw, list) or len(raw) > MAX_HRV_SAMPLES:
        raise SourceError("vfc")
    out = []
    for r in raw:
        if not isinstance(r, list) or len(r) != 2:
            raise SourceError("vfc")
        instant, ms = _epoch(r[0], "vfc", latest), _number(r[1], "vfc", nullable=False)
        if not 0 < ms <= MAX_HRV_MS:
            raise SourceError("vfc")
        out.append((instant, ms))
    return out


def sleep_upload(body, now_utc: datetime) -> dict:
    """The body of a sleep upload: {fuente, zona, desde (aware), sueno, vfc, vfc_tipo}, validated."""
    if not isinstance(body, dict):
        raise SourceError("cuerpo")
    source = body.get("fuente")
    if source not in SOURCES:
        raise SourceError("fuente")
    zone = body.get("zona")
    try:
        ZoneInfo(zone)
    except Exception:   # noqa: BLE001 - unknown, empty or non-string zone
        raise SourceError("zona") from None
    since = _instant(body.get("desde"))
    latest = now_utc.replace(tzinfo=timezone.utc) + timedelta(days=1)
    if since.year < 2000 or since > latest:
        raise SourceError("fecha")
    intervals = _sleep_intervals(body.get("sueno"), latest.timestamp())
    samples = _hrv_samples(body.get("vfc"), latest.timestamp())
    kind = body.get("vfc_tipo")
    if samples and kind not in HRV_KINDS:
        raise SourceError("vfc_tipo")
    return {"fuente": source, "zona": zone, "desde": since, "sueno": intervals, "vfc": samples, "vfc_tipo": kind if samples else None}
