"""Modo sencillo: qué viajes salen en la pantalla única y en qué orden (`ui.sencillo`). Lógica; solo la propia persona.

Solo da el orden y el estado: lo que se pinta (monitos, línea, %) ya viene en `ui.viajes_grupo` y `ui.viaje`.
Forma exacta: {viajes: [{tipo: "grupo", grupo_id, estado: en_camino|llego|sin_ruta, admin} | {tipo: "personal", estado: en_camino|llego}],
puede_empezar: bool}. Orden: en camino con la actividad más reciente primero, luego recién llegados, al final los grupos sin ruta.
Grupos en pausa no salen. Consultas: 1 (grupos de la persona) + 1 (miembros de los que van en camino) + 2 de `viaje_km` (km por persona)."""
import logging
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import viaje_km
from .modelos import Grupo, MiembroGrupo, Viaje

log = logging.getLogger("ahi.sencillo")
NUNCA = date.min


def armar(db: Session, usuario, hoy: date, viaje: dict | None, de_grupo: list[dict]) -> dict:
    """`viaje` = `ui.viaje` y `de_grupo` = `ui.viajes_grupo` ya calculados (se reutilizan, no se recalculan). Nunca tumba el data.json."""
    yo = usuario.id
    personal = viaje["estado"] if isinstance(viaje, dict) and viaje.get("estado") in ("en_camino", "llego") else None
    estados = {t["grupo_id"]: t["estado"] for t in de_grupo or []}
    try:
        filas = db.execute(select(MiembroGrupo.grupo_id, MiembroGrupo.rol, Grupo.nombre, Viaje.desde)
                           .join(Grupo, Grupo.id == MiembroGrupo.grupo_id)
                           .outerjoin(Viaje, Viaje.grupo_id == Grupo.id)
                           .where(MiembroGrupo.usuario_id == yo, MiembroGrupo.pausado.is_(False))).all()
        en_camino = {gid: desde for gid, _, _, desde in filas if estados.get(gid) == "en_camino" and desde is not None}
        miembros: dict[int, list[int]] = {gid: [] for gid in en_camino}
        if en_camino:
            for gid, uid in db.execute(select(MiembroGrupo.grupo_id, MiembroGrupo.usuario_id).where(
                    MiembroGrupo.grupo_id.in_(list(en_camino)), MiembroGrupo.pausado.is_(False))).all():
                miembros[gid].append(uid)
        desde_min = min(list(en_camino.values()) + ([hoy] if personal == "en_camino" else []), default=None)
        km = viaje_km.de_personas(db, {yo, *(u for us in miembros.values() for u in us)}, desde_min) if desde_min else {}
    except Exception:   # noqa: BLE001 - la pantalla no depende de esto para existir
        log.exception("ui.sencillo de usuario %s", yo)
        db.rollback()
        filas, en_camino, miembros, km = [], {}, {}, {}

    def reciente(uids, desde):
        return max((f for u in uids for f, _ in km.get(u, []) if f >= desde), default=NUNCA)

    items = []   # (grupo de orden, -fecha, nombre, entrada)
    for gid, rol, nombre, desde in filas:
        estado = estados.get(gid, "sin_ruta")
        ult = reciente(miembros.get(gid, []), desde) if estado == "en_camino" else NUNCA
        items.append((_RANGO[estado], -ult.toordinal(), nombre.casefold(), {"tipo": "grupo", "grupo_id": gid, "estado": estado, "admin": rol == "admin"}))
    if personal:
        ult = max((f for f, _ in km.get(yo, [])), default=NUNCA) if personal == "en_camino" else NUNCA
        items.append((_RANGO[personal], -ult.toordinal(), "", {"tipo": "personal", "estado": personal}))
    items.sort(key=lambda i: i[:3])
    return {"viajes": [i[3] for i in items], "puede_empezar": personal != "en_camino"}


_RANGO = {"en_camino": 0, "llego": 1, "sin_ruta": 2}
