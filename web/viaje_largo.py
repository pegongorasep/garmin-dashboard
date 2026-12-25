"""How long a trip is once it has started (docs/PLAN_NIVELES_RUTAS.md).

A route's length lives on its tramos (`ViajeTramo.km_ruta`), fixed when the trip starts: the catalog km for a personal trip and km per person x
members for a group trip. A tramo without it (null) started before the levels and keeps measuring the route as it was then (`viaje/legado/`).
Every place that needs «the route as this trip measures it» asks here, so the catalog can change without moving trips that are on their way."""
import viaje as datos_viaje
from dashboard import viaje as v
from viaje import orden


def ruta_en(pais: str, ruta_id: str | None, km_ruta: float | None, grupo: bool, idioma: str = "es") -> dict | None:
    """The route as a trip with this stored length measures it (`km_ruta` None = started before the levels). A group trip takes the group route
    of that id and, if the zone has none, the personal one (never scaled: its stored length is its own)."""
    zona = orden.zone_of(ruta_id)
    if zona is not None:   # a stage of an ordered trip, whichever trip the person is on now: it measures what its tramo stored
        return datos_viaje.ruta_de(zona, ruta_id, idioma=idioma, km=km_ruta)
    if pais in orden.TRIPS and ruta_id:   # a route of another trip, seen while the person is on an ordered one
        pais = (datos_viaje.buscar_ruta(ruta_id)[0] or pais)
    if not ruta_id or pais not in datos_viaje.PAISES:
        return None
    viejo = km_ruta is None
    if grupo:
        r = datos_viaje.ruta_de(pais, ruta_id, grupo=True, idioma=idioma, km=km_ruta, legado=viejo)
        if r is not None:
            return r
    return datos_viaje.ruta_de(pais, ruta_id, idioma=idioma, legado=viejo)


def de_tramo(pais: str, t, grupo: bool, idioma: str = "es") -> dict | None:
    """The route of a tramo, with the length its trip has."""
    return ruta_en(pais, t.ruta, t.km_ruta, grupo, idioma)


def largo_de(pais: str, t, grupo: bool) -> float:
    """What the trip of this tramo measures (its route km)."""
    r = de_tramo(pais, t, grupo)
    return r["km"] if r is not None else float(t.km_ruta or 0.0)


def previos(pais: str, tramos: list, grupo: bool) -> float:
    """Km already done in a route by its closed tramos (in order), each lap judged by the length its own trip had."""
    return v.previos([t.km_fijo for t in tramos], 0.0, [largo_de(pais, t, grupo) for t in tramos])


def vuelta_abierta(pais: str, tramos: list, grupo: bool) -> tuple[float, bool, float | None]:
    """(km done, whether a lap is in progress, its stored length) over the closed tramos of one route and direction, in order. The lap that is
    in progress keeps its length when the route is chosen again: what was walked there belongs to that trip. Nothing in progress: a new one."""
    hecho = previos(pais, tramos, grupo)
    if hecho <= 0.0:
        return 0.0, False, None
    ultimo = next(t for t in reversed(tramos) if t.km_fijo)
    return hecho, True, ultimo.km_ruta
