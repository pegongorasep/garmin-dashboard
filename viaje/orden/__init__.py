"""Ordered trips (docs/PLAN_VIAJES_EN_ORDEN.md, B1): a trip is an ordered list of stages, described in `viaje/orden/<zone>.yaml`.

They live apart from the zones of `viaje.PAISES` on purpose: nothing reads this registry yet (screens, API, passport and prizes come in
B2-B4), so nobody sees them. The format is meant to describe Yucatan, Holland and the Camino later.
A stage id is stored forever in the database as a route id.
"""
import re
from pathlib import Path

import yaml

from dashboard.etapas import stage_km
from viaje import ID_LUGAR, SUFIJO_CAMINATA

FOLDER = Path(__file__).parent
TRIPS = ("baja_california",)   # the registry of ordered trips (not `viaje.PAISES`)
LANGUAGES = ("es", "en")
STAGE_ID = re.compile(r"[a-z][a-z0-9_]{0,29}")


class OrderedTripError(ValueError):
    """The yaml of an ordered trip is badly formed."""


def _text(value, where: str) -> dict:
    if not isinstance(value, dict) or any(not isinstance(value.get(code), str) or not value[code].strip() for code in LANGUAGES):
        raise OrderedTripError(f"{where}: needs a non-empty text in {' and '.join(LANGUAGES)}")
    return {code: value[code].strip() for code in LANGUAGES}


def _number(value, where: str) -> float:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise OrderedTripError(f"{where}: {value!r} is not a number")
    return float(value)


def _place_id(value, where: str) -> str:
    if not isinstance(value, str) or not ID_LUGAR.fullmatch(value):
        raise OrderedTripError(f"{where}: {value!r} is not a place id (lowercase letters, digits and underscore)")
    return value


def _place(raw, where: str, with_km: bool) -> dict:
    """[id, name, lon, lat, drawing, name_en] for the start; [id, name, lon, lat, km, drawing, name_en] for a town (name_en optional)."""
    size = 5 if with_km else 4
    if not isinstance(raw, (list, tuple)) or len(raw) not in (size + 1, size + 2):
        raise OrderedTripError(f"{where}: a place is [id, name, lon, lat, {'km, ' if with_km else ''}drawing, name in English (optional)]")
    place = {"id": _place_id(raw[0], where), "name": str(raw[1]), "lon": _number(raw[2], where), "lat": _number(raw[3], where)}
    if with_km:
        place["km"] = _number(raw[4], where)
    place["drawing"] = str(raw[size])
    place["name_en"] = str(raw[size + 1]) if len(raw) > size + 1 and raw[size + 1] else place["name"]
    return place


def _stage(raw, begin: dict, where: str) -> dict:
    if not isinstance(raw, dict):
        raise OrderedTripError(f"{where}: a stage is a mapping")
    stage_id = raw.get("id")
    if not isinstance(stage_id, str) or not STAGE_ID.fullmatch(stage_id) or stage_id.endswith(SUFIJO_CAMINATA):
        raise OrderedTripError(f"{where}: {stage_id!r} is not a valid stage id")
    where = f"{where}/{stage_id}"
    km = _number(raw.get("km"), f"{where}.km")
    if km <= 0:
        raise OrderedTripError(f"{where}: km must be greater than 0")
    towns = [_place(t, where, True) for t in raw.get("towns") or []]
    if not towns:
        raise OrderedTripError(f"{where}: no towns")
    kms = [t["km"] for t in towns]
    if kms[0] <= 0 or any(b <= a for a, b in zip(kms, kms[1:])):
        raise OrderedTripError(f"{where}: the km of the towns must grow, starting above 0")
    if kms[-1] != km:
        raise OrderedTripError(f"{where}: the last town must be at the km of the stage ({km:g})")
    goal = raw.get("goal", False)
    if not isinstance(goal, bool):
        raise OrderedTripError(f"{where}: goal is true or false")
    return {"id": stage_id, "name": _text(raw.get("name"), f"{where}.name"), "fact": _text(raw.get("fact"), f"{where}.fact"),
            "km": km, "goal": goal, "start": begin, "towns": towns}


def validate(raw: dict, zone: str) -> dict:
    """The trip ready to use; raises `OrderedTripError`. The start of each stage is the end of the previous one (derived, never repeated)."""
    if not isinstance(raw, dict) or raw.get("zone") != zone:
        raise OrderedTripError(f"{zone}: the file does not declare zone: {zone}")
    start = _place(raw.get("start"), f"{zone}.start", False)
    coast = [[_number(x, f"{zone}.coast"), _number(y, f"{zone}.coast")] for x, y in raw.get("coast") or []]
    if len(coast) < 3:
        raise OrderedTripError(f"{zone}: coast is a polygon of land with at least 3 points")
    stages: list = []
    begin = start
    for item in raw.get("stages") or []:
        stage = _stage(item, begin, zone)
        stages.append(stage)
        begin = stage["towns"][-1]
    if not stages:
        raise OrderedTripError(f"{zone}: no stages")
    ids = [s["id"] for s in stages]
    if len(set(ids)) != len(ids):
        raise OrderedTripError(f"{zone}: repeated stage id")
    places = [start["id"]] + [t["id"] for s in stages for t in s["towns"]]
    if len(set(places)) != len(places):
        raise OrderedTripError(f"{zone}: repeated place id")
    if not stages[-1]["goal"]:
        raise OrderedTripError(f"{zone}: the last stage must be a goal")
    return {"zone": zone, "name": _text(raw.get("name"), f"{zone}.name"), "start": start, "coast": coast, "stages": stages}


_CACHE: dict = {}


def load(zone: str) -> dict:
    """Reads and validates `viaje/orden/<zone>.yaml` (once per process)."""
    if zone not in TRIPS:
        raise OrderedTripError(f"unknown ordered trip: {zone}")
    if zone not in _CACHE:
        _CACHE[zone] = validate(yaml.safe_load((FOLDER / f"{zone}.yaml").read_text(encoding="utf-8")), zone)
    return _CACHE[zone]


def stage_ids(zone: str) -> list:
    return [s["id"] for s in load(zone)["stages"]]


def stage_lengths(stage: dict) -> dict:
    """The four lengths of a stage: team (as in the yaml), alone, walking and alone walking. Exact floats."""
    return {"team": stage_km(stage["km"]), "alone": stage_km(stage["km"], alone=True), "walking": stage_km(stage["km"], walking=True),
            "alone_walking": stage_km(stage["km"], alone=True, walking=True)}


def scaled_towns(stage: dict, alone: bool = False, walking: bool = False) -> list:
    """The towns of the stage for that length: same places, km in proportion (the last one at the stage length)."""
    total = stage_km(stage["km"], alone, walking)
    return [{**t, "km": t["km"] / stage["km"] * total} for t in stage["towns"]]
