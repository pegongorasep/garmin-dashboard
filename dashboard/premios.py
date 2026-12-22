"""Prizes per zone (docs/PLAN_BAILES.md): three dances, a pet and the gold zone stamp. Pure: thresholds come from `viaje/<zone>.yaml`."""
from functools import lru_cache

from viaje import cargar

CLAVES = ("baile1", "baile2", "baile3", "mascota")   # km prizes, in the order they are won
MASCOTAS = {"yucatan": ("flamenco", "iguana"), "holanda": ("vaca", "bici"), "camino_primitivo": ("perrito", "burro")}


@lru_cache(maxsize=None)
def _umbrales(zona: str) -> tuple:
    rutas = cargar(zona)["rutas"]   # personal routes only
    km = [r["km"] for r in rutas]
    # The road of the zone, each km once: a route whose stops are the start of a longer route is the same road (the Camino: every route starts in
    # Grado and goes further), so only the longest counts. Yucatán and Holanda have separate routes: all count.
    paradas = [[p["id"] for p in r["paradas"]] for r in rutas]
    total = sum(r["km"] for r, a in zip(rutas, paradas) if not any(o != a and o[:len(a)] == a for o in paradas))
    return tuple(int(round(v)) for v in (min(km), total / 3, 2 * total / 3, total))


def umbrales(zona: str) -> dict:
    """{baile1, baile2, baile3, mascota} in whole km: shortest personal route, 1/3 and 2/3 of the zone's road (routes that are the start of a longer one count once), and the whole road."""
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
def puntos_para(zona: str) -> dict:
    """{prize key: points it needs} (docs/PLAN_RUTAS_CAMINATA.md), in the order the prizes are won.
    camino / secciones: dances at points 1, 2, 3 and the pet at the last of the zone's `puntos` (the Camino: 4).
    region: N = distinct routes (personal and group, by id). Dances at 1, 2, 3 when N <= 6 and at 1, 2, 4 when N >= 7;
    pet = 4 when N <= 6, else N - 2 (N = 7 -> 5, 8 -> 6; beyond 8 the same rule is extrapolated)."""
    d = cargar(zona)
    if d["tipo"] != "region":
        return dict(zip(CLAVES, (1, 2, 3, max(4, len(d["puntos"])))))
    n = len({r["id"] for r in d["rutas"] + d["grupo"]})
    return dict(zip(CLAVES, (1, 2, 3, 4) if n <= 6 else (1, 2, 4, n - 2)))


def debidos(zona: str, n_puntos: int) -> list[str]:
    """Prize keys due with `n_puntos` new points in the zone, in order."""
    return [c for c, p in puntos_para(zona).items() if n_puntos >= p]


@lru_cache(maxsize=None)
def destinos(zona: str) -> frozenset:
    """Last stop id of every route of the zone, personal and group."""
    d = cargar(zona)
    return frozenset(r["paradas"][-1]["id"] for r in d["rutas"] + d["grupo"])


def sello_oro(zona: str, alcanzados) -> bool:
    """Gold zone stamp: every destination of the zone has been reached."""
    return destinos(zona) <= set(alcanzados)
