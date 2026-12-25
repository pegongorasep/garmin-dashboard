"""«Tu más larga»: the run (or walk, told apart) that is the person's longest ever, with at least `MIN_PREVIAS` of that type before.
Pure; distances in km with one decimal, the way the cards say them."""
from datetime import date

from dashboard.metricas import comun

MIN_PREVIAS = 3
TIPOS = ("corrida", "caminata")


def _tipo(actividad: dict, config: dict) -> str | None:
    from dashboard.semanal import WALK_TYPES   # lazy: semanal imports the metrics package
    if comun.classify(actividad, config) == "run":
        return "corrida"
    return "caminata" if actividad["activityType"]["typeKey"] in WALK_TYPES else None


def _km(actividad: dict) -> float:
    return round((actividad.get("distance") or 0) / 1000, 1)


def es_record(km: float, previas: list) -> bool:
    """True when `km` beats every earlier distance and there were at least `MIN_PREVIAS` of them."""
    return len(previas) >= MIN_PREVIAS and km > 0 and km > max(previas)


def de_hoy(hoy: date, data: dict, config: dict) -> list:
    """[{tipo «corrida»|«caminata», km}] for the types whose longest ever was done today (runs first); [] when none."""
    hechas, previas = {}, {t: [] for t in TIPOS}
    for a in data["activities"]:
        tipo = _tipo(a, config)
        if tipo is None:
            continue
        dia = comun.day_of(a)
        if dia == hoy:
            hechas.setdefault(tipo, []).append(_km(a))
        elif dia < hoy:
            previas[tipo].append(_km(a))
    return [{"tipo": t, "km": max(hechas[t])} for t in TIPOS if t in hechas and es_record(max(hechas[t]), previas[t])]


def de_semana(ini: date, fin: date, data: dict, config: dict) -> float | None:
    """The km of the longest run of ini..fin when it is the longest ever (with 3+ runs before `ini`... and before it inside the week); else None."""
    corridas = [(comun.day_of(a), _km(a)) for a in data["activities"] if _tipo(a, config) == "corrida"]
    semana = [km for d, km in corridas if ini <= d <= fin]
    if not semana:
        return None
    return max(semana) if es_record(max(semana), [km for d, km in corridas if d < ini]) else None
