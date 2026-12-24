"""Which levels of the route ladder are open for a person or a group (docs/PLAN_NIVELES_RUTAS.md). The rule is `dashboard/niveles.py`; here the
history it needs is read from the database. Python decides; the screen only paints `locked` and the text."""
import sqlalchemy as sa
from sqlalchemy.orm import Session

import viaje as datos_viaje
from dashboard import niveles

from . import viaje_largo
from .modelos import Sello, Viaje, ViajeTramo


def _niveles(rutas) -> set[int]:
    return {n for r in rutas if (n := datos_viaje.nivel_de(r)) is not None}


def terminados_personal(db: Session, uid: int) -> set[int]:
    """The levels a person finished: their own stamps (`clave` «p»; an arrival, or passing the destination of the route), before the levels too."""
    return _niveles(db.scalars(sa.select(Sello.ruta).where(Sello.usuario_id == uid, Sello.clave == "p", Sello.idas >= 1)))


def terminados_grupo(db: Session, grupo_id: int) -> set[int]:
    """The levels a group finished: the laps it closed as arrived and the stamps with its own mark (`g<id>`). Never what its members did alone."""
    laps = db.scalars(sa.select(ViajeTramo.ruta).join(Viaje, Viaje.id == ViajeTramo.viaje_id)
                      .where(Viaje.grupo_id == grupo_id, ViajeTramo.terminado.is_(True)).distinct())
    sellos = db.scalars(sa.select(Sello.ruta).where(Sello.clave == f"g{grupo_id}", Sello.idas >= 1).distinct())
    return _niveles([*laps, *sellos])


def abiertos(db: Session, uid: int | None = None, grupo_id: int | None = None) -> set[int]:
    """The open levels of a group (`grupo_id`) or, without it, of the person `uid`."""
    if grupo_id is not None:
        return niveles.abiertos(terminados_grupo(db, grupo_id), grupo=True)
    return niveles.abiertos(terminados_personal(db, uid))


def motivos(request_t, rutas: list, abiertos_: set[int], grupo: bool) -> dict:
    """{route id: why it is still closed} for the closed routes of a list (the ones with a level that is not open). `request_t(key, **vars)`
    writes a text in the person's language. Personal levels 6 and 7 add «or do it as a group»."""
    out = {}
    for r in rutas:
        nivel = r.get("nivel")
        if nivel is None or nivel in abiertos_:
            continue
        n = niveles.para_abrir(nivel, abiertos_)
        clave = "viaje.g_cerrada" if grupo else "viaje.cerrada_o_grupo" if nivel >= niveles.GRUPO_DESDE else "viaje.cerrada"
        out[r["id"]] = request_t(clave, n=n)
    return out


def en_curso(pais: str, tramos: list, ruta_id: str, grupo: bool) -> bool:
    """Whether a route has a lap in progress (open, or saved km): what was walked there belongs to a trip that started, so the route can be taken
    up again even if its level is closed now."""
    propios = [t for t in tramos if t.ruta == ruta_id and not t.terminado and (t.sentido or "ida") == "ida"]
    return any(not t.cerrado for t in propios) or viaje_largo.vuelta_abierta(pais, [t for t in propios if t.cerrado], grupo)[1]


def puede_elegir(db: Session, pais: str, ruta_id: str, tramos: list, uid: int | None = None, grupo_id: int | None = None) -> bool:
    """May this person or group start `ruta_id` now? Routes outside the ladder always; a level that is open; or a lap already in progress."""
    nivel = datos_viaje.nivel_de(ruta_id)
    if nivel is None or nivel in abiertos(db, uid, grupo_id):
        return True
    return en_curso(pais, tramos, ruta_id, grupo_id is not None)


def solo_abiertas(rutas: list, abiertos_: set[int]) -> list:
    """The routes a person or group may start: the ones with an open level and those outside the ladder."""
    return [r for r in rutas if r.get("nivel") is None or r["nivel"] in abiertos_]
