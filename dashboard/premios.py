"""Prizes per zone (docs/PLAN_BAILES.md): three dances, a pet and the gold zone stamp. Pure: thresholds come from `viaje/<zone>.yaml`."""
from functools import lru_cache

from viaje import cargar

CLAVES = ("baile1", "baile2", "baile3", "mascota")   # km prizes, in the order they are won
MASCOTAS = {"yucatan": ("flamenco", "iguana"), "holanda": ("vaca", "bici"), "camino_primitivo": ("perrito", "burro"),
            "baja_california": ("correcaminos", "zorrito")}
# Ordered trips (docs/PLAN_VIAJES_EN_ORDEN.md, B4): the prizes come by NUMBER of distinct stamps, any order, alone or in a group. The thresholds live
# here and only here (the owner may still change them): (prize key, stamps it asks for), in the order they are won. A key that is not a dance or
# the pet is a piece of clothing (`COSA_DE_ROPA`: the wardrobe thing it gives). The gold stamp is not here: it is every destination of the trip.
POR_SELLOS = {"baja_california": (("baile1", 1), ("paliacate", 2), ("baile2", 3), ("botas", 4), ("baile3", 5), ("cinturon", 6),
                                  ("mascota", 7), ("chaleco", 8), ("sombrero", 9))}
COSA_DE_ROPA = {"baja_california": {"paliacate": "paliacate_baja", "botas": "botas_vaqueras", "cinturon": "cinto_hebilla",
                                     "chaleco": "chaleco_vaquero", "sombrero": "sombrero_vaquero"}}
ROPA = tuple(dict.fromkeys(k for cosas in COSA_DE_ROPA.values() for k in cosas))   # every clothing prize key (the Premio column holds 10 characters)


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


def puntos_para(zona: str) -> dict:
    """{prize key: points it needs}: one rule for every zone type (docs/PLAN_RUTAS_CAMINATA.md): dances at points 1, 2, 3 and the pet at the 4th.
    What a point is depends on the zone (camino: each of its `puntos`, which must be at least 4; region: each distinct route finished).
    An ordered trip has its own table (`POR_SELLOS`): points = distinct stamps."""
    if zona in POR_SELLOS:
        return dict(POR_SELLOS[zona])
    return dict(zip(CLAVES, (1, 2, 3, 4)))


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
