"""`ui.pendiente`: the one thing waiting for the person on Hoy, decided here (fixed-height line, at most one item). Priority: a pet waiting to be
chosen, then the personal trip arrived with no next route (with the saved km) (a group without route is said by its own card, not here).
{tipo: mascota|viaje, texto, href} or None. Never breaks the data.json."""
import logging
from datetime import date

from sqlalchemy.orm import Session

import viaje as datos_viaje
from dashboard import i18n
from dashboard import unidades as unidades_mod

from . import premios, viaje_estado
from .modelos import Usuario

log = logging.getLogger("ahi.pendientes")


def de(db: Session, usuario: Usuario, hoy: date, idioma: str, viaje: dict | None, sencillo: dict | None, unidad: str = "km",
       premios_filas: list | None = None, mudos: set | frozenset = frozenset()) -> dict | None:
    """`viaje` = `ui.viaje`, `sencillo` = `ui.sencillo` (already computed). `unidad`: km | mi. `premios_filas`: the person's `Premio` rows if read. `mudos`: {(zone, key)} silenced prizes (0 km in the trip that gave them)."""
    try:
        filas_p = premios.todos(db, usuario.id) if premios_filas is None else premios_filas
        zona = next((p.zona for p in sorted(filas_p, key=lambda q: (q.fecha, q.id)) if p.clave == "mascota" and p.eleccion is None
                     and (p.zona, p.clave) not in mudos), None)
        if zona in datos_viaje.PAISES:
            texto = i18n.t("pendiente.mascota", idioma, zona=datos_viaje.cargar(zona, idioma)["corto"])
            return {"tipo": "mascota", "texto": texto, "href": f"#monito/{zona}"}
        if isinstance(viaje, dict) and viaje.get("estado") == "llego":
            saldo = viaje_estado.sobrante(db, usuario)
            if saldo >= 0.1:
                cifra = f"{unidades_mod.distance(saldo, unidad, 1):g}"
                texto = i18n.t("pendiente.viaje_km", idioma, km=f"{cifra} {unidades_mod.label(unidad)}")
            else:
                texto = i18n.t("pendiente.viaje", idioma)
            return {"tipo": "viaje", "texto": texto, "href": "#viaje/mio"}
        # a group without route is NOT repeated here: its own card and the Viajes strip already say it (simulation 2: three lines for one fact)
    except Exception:   # noqa: BLE001 - Hoy works without this line
        log.exception("ui.pendiente de usuario %s", usuario.id)
        db.rollback()
    return None
