"""The sync config the server sends to the phone apps as `fuentes` (docs/PLAN_APP_OBEDECE.md): the one place to change a
number. Edit here and deploy the web; installed apps pick it up on their next version check or upload. The apps clamp every
value to a safe range, so a wrong number here cannot break them."""
import copy

# Raise RESCAN_ID to make every installed app re-read RESCAN_DAYS days once (docs/PLAN_PAUSAS.md).
RESCAN_ID = 1
RESCAN_DAYS = 30
# Raise DIAGNOSTIC_ID to make every connected app send one diagnostic-only upload.
DIAGNOSTIC_ID = 0

_CONFIG = {
    "activa": True,   # kill switch: false = the apps read and upload nothing
    "max_dias_releer": 30,   # ceiling of any re-read, days (app clamp 1..90)
    "lote": 20,   # activities per upload (1..50)
    "cada_min": 15,   # minutes between background syncs (15..1440); 15 = what the apps did before this config existed
    "fc_min": 25,   # heart-rate sample bounds, bpm (20..260, fc_min < fc_max)
    "fc_max": 250,
    "extras": [],   # workout metadata names to send (iOS HKWorkout.metadata keys); at most 20
}


ORDER_STRIDE = 100_000   # per-account id = global id * STRIDE + the account's counter


def effective_id(global_id: int, counter: int) -> int:
    """The id an account sees: the global one with no order; with an order it exceeds anything the app stored and a later global raise still beats it."""
    return global_id * ORDER_STRIDE + counter if counter > 0 else global_id


def fuentes(counters: tuple[int, int | None, int] | None = None) -> dict:
    """A fresh copy of the `fuentes` object (callers may not change the shared values). `counters` = one account's
    (re-read orders, days of the last one, diagnostic orders) from `account_counters`; None or zeros = the global config."""
    rescan_n, days, diag_n = counters or (0, None, 0)
    out = {"activa": _CONFIG["activa"], "releer": {"id": effective_id(RESCAN_ID, rescan_n), "dias": RESCAN_DAYS},
           "diagnostico": {"id": effective_id(DIAGNOSTIC_ID, diag_n)},
           **copy.deepcopy({k: v for k, v in _CONFIG.items() if k != "activa"})}
    if rescan_n > 0 and days is not None:
        out["releer"]["dias"] = max(1, min(int(days), _CONFIG["max_dias_releer"]))
    return out


def account_counters(user) -> tuple[int, int | None, int]:
    return (user.fuentes_releer_n or 0, user.fuentes_dias, user.fuentes_diag_n or 0)
