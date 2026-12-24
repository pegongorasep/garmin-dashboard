"""`ui.pendiente`: the one thing waiting for the person on Hoy, decided here (fixed-height line, at most one item). Priority: a pet waiting to be
chosen, then the personal trip arrived with no next route (with the saved km), then a group of theirs with no route that they may choose.
{tipo: mascota|viaje|grupo, texto, href} or None. Never breaks the data.json."""
import logging
from datetime import date

import sqlalchemy as sa
from sqlalchemy.orm import Session

import viaje as datos_viaje
from dashboard import i18n
from dashboard import unidades as unidades_mod

from . import premios, viaje_estado
from .modelos import Grupo, MiembroGrupo, Usuario

log = logging.getLogger("ahi.pendientes")


def de(db: Session, usuario: Usuario, hoy: date, idioma: str, viaje: dict | None, sencillo: dict | None, unidad: str = "km",
       premios_filas: list | None = None) -> dict | None:
    """`viaje` = `ui.viaje`, `sencillo` = `ui.sencillo` (already computed). `unidad`: km | mi. `premios_filas`: the person's `Premio` rows if read."""
    try:
        filas_p = premios.todos(db, usuario.id) if premios_filas is None else premios_filas
        zona = next((p.zona for p in sorted(filas_p, key=lambda q: (q.fecha, q.id)) if p.clave == "mascota" and p.eleccion is None), None)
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
        sin_ruta = [t["grupo_id"] for t in (sencillo or {}).get("viajes") or []
                    if t.get("tipo") == "grupo" and t.get("estado") == "sin_ruta" and t.get("puede_elegir")]
        if sin_ruta:
            fila = db.execute(sa.select(Grupo.id, Grupo.nombre).join(MiembroGrupo, MiembroGrupo.grupo_id == Grupo.id)
                              .where(MiembroGrupo.usuario_id == usuario.id, Grupo.id.in_(sin_ruta)).order_by(Grupo.id)).first()
            if fila is not None:
                return {"tipo": "grupo", "texto": i18n.t("pendiente.grupo", idioma, grupo=fila.nombre), "href": f"#juntos/{fila.id}/viaje"}
    except Exception:   # noqa: BLE001 - Hoy works without this line
        log.exception("ui.pendiente de usuario %s", usuario.id)
        db.rollback()
    return None
