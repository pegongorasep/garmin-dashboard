"""What is missing from the watch data, seen from what reached the web (pure). Tells «permission missing» (only Android says
what was granted) from «it used to arrive and stopped»; a kind that never arrived with its permission given is the watch's business
and never warns."""
from datetime import date

KINDS = ("workouts", "heart", "sleep", "hrv")   # the rows of the connect screen
ANDROID_PERMISSIONS = {"workouts": ("READ_EXERCISE", "READ_DISTANCE"), "heart": ("READ_HEART_RATE", "READ_RESTING_HEART_RATE"),
                       "sleep": ("READ_SLEEP",), "hrv": ("READ_HEART_RATE_VARIABILITY",)}
PERMISSION_ID, STOPPED_ID = "reloj_permiso", "reloj_parado"   # `avisos_ocultos`: «Ahora no», one per reason
WORKOUT_DAYS = 7
SLEEP_NIGHTS = 3
HEART_WORKOUTS = 3
MAX_IDS = 60


def missing_groups(permissions: list | None) -> list[str]:
    """Groups with a permission not given; [] when the phone does not say what was granted (`permissions` None: iOS)."""
    if permissions is None:
        return []
    return [k for k in KINDS if any(p not in permissions for p in ANDROID_PERMISSIONS[k])]


def _since(days: list, today: date) -> int | None:
    return (today - max(days)).days if days else None


def warnings(today: date, workouts: list, sleep: list, hrv: list, resting: list, permissions: list | None = None,
             hidden: frozenset | set = frozenset()) -> dict:
    """`workouts`: [(date, id, has_heart_rate)] oldest first; `sleep`, `hrv`, `resting`: dates with data; `permissions`: what Android
    granted, None when unknown. Returns {missing, summary, stopped, sleep_nights, heart}:
    summary: the one line of Hoy, {motivo: permiso|parado, id, n, todo} or None («Ahora no» hides a reason for good);
    sleep_nights: nights without sleep when it stopped, else None; heart: {ids, permiso} for the workouts without heart rate, or None."""
    missing = missing_groups(permissions)
    workout_days = [d for d, _, _ in workouts]
    quiet_workouts = _since(workout_days, today)
    quiet_all = _since(workout_days + list(sleep) + list(hrv) + list(resting), today)
    stopped = None
    if quiet_all is not None and quiet_all >= WORKOUT_DAYS:
        stopped = {"n": quiet_all, "todo": True}
    elif "workouts" not in missing and quiet_workouts is not None and quiet_workouts >= WORKOUT_DAYS:
        stopped = {"n": quiet_workouts, "todo": False}
    summary = None
    if missing and PERMISSION_ID not in hidden:
        summary = {"motivo": "permiso", "id": PERMISSION_ID, "n": len(missing), "todo": False}
    elif stopped and STOPPED_ID not in hidden:
        summary = {"motivo": "parado", "id": STOPPED_ID, **stopped}
    quiet_sleep = _since(list(sleep), today)
    sleep_nights = quiet_sleep if "sleep" not in missing and quiet_sleep is not None and quiet_sleep >= SLEEP_NIGHTS else None
    heart = None
    last = workouts[-HEART_WORKOUTS:]
    heart_stopped = len(last) == HEART_WORKOUTS and not any(h for *_, h in last) and any(h for *_, h in workouts[:-HEART_WORKOUTS])
    if "heart" in missing or heart_stopped:
        ids = [i for _, i, has in workouts if not has]
        if "heart" not in missing:   # it stopped: only the ones since the last with heart rate
            since = max(n for n, (_, _, has) in enumerate(workouts) if has)
            ids = [i for _, i, _ in workouts[since + 1:]]
        if ids:
            heart = {"ids": ids[-MAX_IDS:], "permiso": "heart" in missing}
    return {"missing": missing, "summary": summary, "stopped": stopped is not None, "sleep_nights": sleep_nights, "heart": heart}
