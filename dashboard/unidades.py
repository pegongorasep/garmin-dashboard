"""Distance and pace units (km or miles). Pure: no I/O.

Everything is stored in metric; these helpers only convert for display and for form input.
"""
MI_M = 1609.344
KM_PER_MI = MI_M / 1000
UNITS = ("km", "mi")
DEFAULT = "km"
MILE_REGIONS = ("US", "LR", "MM")


def normalize(u) -> str:
    """Any value -> "km" or "mi" (anything unknown falls back to km)."""
    u = str(u or "").strip().lower()
    return u if u in UNITS else DEFAULT


def label(u) -> str:
    return normalize(u)


def _factor(u) -> float:
    return KM_PER_MI if normalize(u) == "mi" else 1.0


def distance(km: float, u, dec: int = 1) -> float:
    """Kilometers -> the person's unit, rounded to `dec` decimals."""
    return round(km / _factor(u), dec)


def pace(s_per_km: float, u) -> float:
    """Pace in seconds per km -> seconds per unit (seconds per mile for "mi")."""
    return s_per_km * _factor(u)


def to_meters(value: float, u) -> float:
    """A distance typed in the person's unit -> meters."""
    return value * _factor(u) * 1000


def unit_from_locale(accept_language) -> str:
    """First language tag of an Accept-Language header: miles only for US, LR, MM regions; no region = km."""
    first = str(accept_language or "").split(",")[0].split(";")[0].strip().replace("_", "-")
    parts = first.split("-")
    region = next((p.upper() for p in parts[1:] if len(p) == 2 and p.isalpha()), "")
    return "mi" if region in MILE_REGIONS else DEFAULT
