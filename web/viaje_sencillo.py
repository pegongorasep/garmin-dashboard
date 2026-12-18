"""Modo sencillo: qué viajes salen en la pantalla única y en qué orden (`ui.sencillo`). Lógica; solo la propia persona.

Solo da el orden y el estado: lo que se pinta (monitos, línea, %) ya viene en `ui.viajes_grupo` y `ui.viaje`.
Forma exacta: {viajes: [{tipo: "grupo", grupo_id, estado: en_camino|llego|sin_ruta, admin} | {tipo: "personal", estado: en_camino|llego}],
puede_empezar: bool}. Orden: en camino con la actividad más reciente primero, luego recién llegados, al final los grupos sin ruta.
Con el interruptor de Viajes (docs/PLAN_VIAJES.md V3) el orden es: en camino (arriba lo más nuevo, sea actividad o mensaje del chat), recién llegados,
grupos sin ruta y, siempre al final, Tu viaje (personal). Grupos en pausa no salen. Consultas: 1 (grupos de la persona) + 1 (miembros de los que van en camino) + 2 de `viaje_km` (km por persona)."""
import logging
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from dashboard import i18n

from . import interruptor, viaje_km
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
    nuevo = interruptor.viajes(usuario)
    mensajes = {}
    if nuevo and filas:
        try:
            from . import chat   # import tardío: chat importa más módulos de la web
            mensajes = chat.ultimo_por_grupo(db, [f[0] for f in filas])
        except Exception:   # noqa: BLE001
            log.exception("ui.sencillo: último mensaje de usuario %s", yo)
            db.rollback()

    def reciente(uids, desde):
        return max((f for u in uids for f, _ in km.get(u, []) if f >= desde), default=NUNCA)

    items = []   # (grupo de orden, -fecha, nombre, entrada)
    for gid, rol, nombre, desde in filas:
        estado = estados.get(gid, "sin_ruta")
        ult = reciente(miembros.get(gid, []), desde) if estado == "en_camino" else NUNCA
        if nuevo and gid in mensajes:
            ult = max(ult, mensajes[gid].date())
        items.append((_RANGO[estado], -ult.toordinal(), nombre.casefold(), {"tipo": "grupo", "grupo_id": gid, "estado": estado, "admin": rol == "admin"}))
    if personal:
        ult = max((f for f, _ in km.get(yo, [])), default=NUNCA) if personal == "en_camino" else NUNCA
        items.append((3 if nuevo else _RANGO[personal], -ult.toordinal(), "", {"tipo": "personal", "estado": personal}))
    items.sort(key=lambda i: i[:3])
    return {"viajes": [i[3] for i in items], "puede_empezar": personal != "en_camino"}


_RANGO = {"en_camino": 0, "llego": 1, "sin_ruta": 2}


def linea_hoy(base: dict, viaje: dict | None, de_grupo: list[dict], idioma: str = "es") -> dict | None:
    """`ui.hoy_linea` {texto, estado: toca|descanso|hecho} (V2 de docs/PLAN_VIAJES.md): lo de hoy en una línea para arriba de Viajes.
    Pura: `base` = el data.json sin la parte de la persona (usa `hoy.tarjeta` y `plan.semanas`), `viaje` = `ui.viaje`, `de_grupo` = `ui.viajes_grupo`.
    None si no hay una sesión que decir (sin plan, en pausa, plan terminado). Con «toca» suma `≈ N km` (los km de la sesión que ya estima el plan)
    y, si esos km alcanzan lo que falta para el siguiente lugar de un viaje en camino (el primero), «y X llega a Y»."""
    tarjeta = (base.get("hoy") or {}).get("tarjeta") or {}
    tipo = tarjeta.get("tipo")
    if tipo in ("hecha_hoy", "otra", "completa"):
        return {"texto": i18n.t("viaje.hoy_linea.hecho", idioma), "estado": "hecho"}
    ses = tarjeta.get("sesion") if tipo == "sesion" else None
    if not ses:
        return None
    if tarjeta.get("version") == "descanso":
        return {"texto": i18n.t("viaje.hoy_linea.descanso", idioma), "estado": "descanso"}
    suave = tarjeta.get("version") == "suave" and ses.get("easy")
    minutos = (ses["easy"] if suave else ses).get("minutes") or ses.get("minutes") or 0
    texto = i18n.t("viaje.hoy_linea.toca_suave" if suave else "viaje.hoy_linea.toca", idioma, min=f"{minutos:g}")
    km = _km_de_hoy(base, tarjeta["sesion_id"], ses, minutos)
    en_camino = [v for v in [(viaje or {}), *(de_grupo or [])] if v.get("estado") == "en_camino"]
    if km:
        n = len(en_camino)
        texto += " · " + i18n.t("viaje.hoy_linea.km_n" if n > 1 else "viaje.hoy_linea.km_1" if n else "viaje.hoy_linea.km", idioma, km=f"{km:g}", n=n)
        llega = next((v for v in en_camino if (v.get("falta") or {}).get("km") is not None and km >= v["falta"]["km"]), None)
        if llega:
            lugar = llega["falta"]["lugar"]
            texto += "… " + (i18n.t("viaje.hoy_linea.llega_grupo", idioma, grupo=llega["grupo"], lugar=lugar) if llega.get("grupo")
                             else i18n.t("viaje.hoy_linea.llega_yo", idioma, lugar=lugar))
    return {"texto": texto, "estado": "toca"}


def _km_de_hoy(base: dict, sesion_id: str, ses: dict, minutos: float) -> float | None:
    """Los km que el plan estima para la sesión de hoy (`km_est` de la semana actual); en versión suave, en proporción a sus minutos."""
    plan = base.get("plan") or {}
    semana = next((s for s in plan.get("semanas") or [] if s.get("n") == plan.get("semana_actual")), None)
    est = next((s.get("km_est") for s in (semana or {}).get("sessions") or [] if s.get("id") == sesion_id), None)
    if not est or not ses.get("minutes"):
        return None
    return round(est * minutos / ses["minutes"] * 2) / 2 or None
