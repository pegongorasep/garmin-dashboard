"""Prizes per zone (docs/PLAN_BAILES.md): three dances, a pet and the gold zone stamp. Pure: thresholds come from `viaje/<zone>.yaml`."""
from functools import lru_cache

from viaje import cargar

CLAVES = ("baile1", "baile2", "baile3", "mascota")   # km prizes, in the order they are won
MASCOTAS = {"yucatan": ("flamenco", "iguana"), "holanda": ("vaca", "bici"), "camino_primitivo": ("perrito", "burro")}


@lru_cache(maxsize=None)
def _umbrales(zona: str) -> tuple:
    km = [r["km"] for r in cargar(zona)["rutas"]]   # personal routes only
    total = sum(km)
    return tuple(int(round(v)) for v in (min(km), total / 3, 2 * total / 3, total))


def umbrales(zona: str) -> dict:
    """{baile1, baile2, baile3, mascota} in whole km: shortest personal route, 1/3 and 2/3 of the personal routes' sum, and the sum."""
    return dict(zip(CLAVES, _umbrales(zona)))


def ganados(zona: str, km: float) -> list[str]:
    """Prizes earned with `km` in the zone, in order."""
    return [c for c, u in zip(CLAVES, _umbrales(zona)) if km >= u]


def siguiente(zona: str, km: float) -> dict | None:
    """The next prize still to win: {clave, falta_km}; None when all are won."""
    for c, u in zip(CLAVES, _umbrales(zona)):
        if km < u:
            return {"clave": c, "falta_km": u - km}
    return None


@lru_cache(maxsize=None)
def destinos(zona: str) -> frozenset:
    """Last stop id of every route of the zone, personal and group."""
    d = cargar(zona)
    return frozenset(r["paradas"][-1]["id"] for r in d["rutas"] + d["grupo"])


def sello_oro(zona: str, alcanzados) -> bool:
    """Gold zone stamp: every destination of the zone has been reached."""
    return destinos(zona) <= set(alcanzados)
