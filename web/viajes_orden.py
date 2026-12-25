"""Modo sencillo: qué viajes salen en la pantalla única y en qué orden (`ui.sencillo`). Lógica; solo la propia persona.

Solo da el orden y el estado: lo que se pinta (monitos, línea, %) ya viene en `ui.viajes_grupo` y `ui.viaje`.
Forma exacta: {viajes: [{tipo: "grupo", grupo_id, estado: en_camino|llego|sin_ruta, admin, linea} | {tipo: "personal", estado: en_camino|llego|sin_ruta, linea}],
puede_empezar: bool}. Orden (docs/historial/PLAN_VIAJES.md V3): los grupos más activos primero (actividades de sus miembros más mensajes de
persona en el chat, últimos 7 días; `actividad_grupos`), desempate lo más nuevo y luego el nombre; el estado del viaje ya no manda. Siempre al
final, Tu viaje (personal; siempre sale, `sin_ruta` si aún no empieza). Grupos en pausa no salen. Consultas: 1 (grupos de la persona) + 1 (miembros de los que van en camino) + 2 de `viaje_km`
(km por persona) y 1 (miembros de todos) + 2 (actividades) + 1 (mensajes) + 1 (último mensaje), todas agrupadas."""
import logging
from datetime import date, datetime, timedelta

import sqlalchemy as sa
from sqlalchemy import select
from sqlalchemy.orm import Session

from dashboard import i18n, unidades as unidades_mod

from . import viaje_km
from .modelos import ActividadManual, ChatMensaje, DatoGarmin, Grupo, MiembroGrupo, Usuario, Viaje

log = logging.getLogger("ahi.sencillo")
NUNCA = date.min
DIAS_ACTIVIDAD = 7


def actividad_grupos(miembros: dict[int, list[int]], actividades: dict[int, int], mensajes: dict[int, int]) -> dict[int, int]:
    """Puro. {grupo_id: actividades de sus miembros + mensajes de persona}; `actividades` = {usuario_id: cuántas} y `mensajes` = {grupo_id: cuántos}."""
    return {g: sum(actividades.get(u, 0) for u in us) + mensajes.get(g, 0) for g, us in miembros.items()}


def _conteos_semana(db: Session, grupo_ids: list[int], hoy: date) -> dict[int, int]:
    """Actividad de los últimos 7 días de cada grupo (cualquier tipo, Garmin y a mano; mensajes de persona), en consultas agrupadas para todos."""
    desde = hoy - timedelta(days=DIAS_ACTIVIDAD - 1)
    miembros: dict[int, list[int]] = {g: [] for g in grupo_ids}
    for gid, uid in db.execute(select(MiembroGrupo.grupo_id, MiembroGrupo.usuario_id).where(
            MiembroGrupo.grupo_id.in_(grupo_ids), MiembroGrupo.pausado.is_(False))).all():
        miembros[gid].append(uid)
    ids = {u for us in miembros.values() for u in us}
    actividades: dict[int, int] = {}
    if ids:
        inicio = DatoGarmin.contenido["startTimeLocal"].as_string()
        for uid, n in db.execute(select(DatoGarmin.usuario_id, sa.func.count()).where(
                DatoGarmin.usuario_id.in_(ids), DatoGarmin.tipo == "actividad", inicio >= desde.isoformat()).group_by(DatoGarmin.usuario_id)):
            actividades[uid] = n
        for uid, n in db.execute(select(ActividadManual.usuario_id, sa.func.count()).where(
                ActividadManual.usuario_id.in_(ids), ActividadManual.fecha >= desde).group_by(ActividadManual.usuario_id)):
            actividades[uid] = actividades.get(uid, 0) + n
    mensajes = {g: n for g, n in db.execute(select(ChatMensaje.grupo_id, sa.func.count()).where(
        ChatMensaje.grupo_id.in_(grupo_ids), ChatMensaje.tipo == "persona", ChatMensaje.borrado.is_(False),
        ChatMensaje.creado >= datetime.combine(desde, datetime.min.time())).group_by(ChatMensaje.grupo_id))}
    return actividad_grupos(miembros, actividades, mensajes)


def _nombres_de_admin(db: Session, grupo_ids: list[int]) -> dict[int, str]:
    """{group id: first name of its oldest admin} for the groups a non-admin looks at without a route (`titular` names who has not picked)."""
    if not grupo_ids:
        return {}
    try:
        filas = db.execute(select(MiembroGrupo.grupo_id, Usuario.nombre, Usuario.correo).join(Usuario, Usuario.id == MiembroGrupo.usuario_id)
                           .where(MiembroGrupo.grupo_id.in_(grupo_ids), MiembroGrupo.rol == "admin", Usuario.borrado.is_(None))
                           .order_by(MiembroGrupo.unido, MiembroGrupo.id)).all()
    except Exception:   # noqa: BLE001 - the screen does not depend on this
        db.rollback()
        return {}
    salida: dict[int, str] = {}
    for gid, nombre, correo in filas:
        salida.setdefault(gid, (nombre or correo.split("@")[0]).split()[0])
    return salida


def armar(db: Session, usuario, hoy: date, viaje: dict | None, de_grupo: list[dict], idioma: str = "es", unidades: str = "km") -> dict:
    """`viaje` = `ui.viaje` y `de_grupo` = `ui.viajes_grupo` ya calculados (se reutilizan, no se recalculan). Nunca tumba el data.json.
    Cada viaje lleva su `titular` (ver `titular`) y la salida `nuevo`: las opciones del «+ Nuevo viaje» (empezar, crear, unirme)."""
    yo = usuario.id
    personal = viaje["estado"] if isinstance(viaje, dict) and viaje.get("estado") in ("en_camino", "llego") else None
    estados = {t["grupo_id"]: t["estado"] for t in de_grupo or []}
    por_grupo = {t["grupo_id"]: t for t in de_grupo or []}
    try:
        filas = db.execute(select(MiembroGrupo.grupo_id, MiembroGrupo.rol, Grupo.nombre, Viaje.desde, MiembroGrupo.pausado)   # paused groups stay: the tab says «en pausa»
                           .join(Grupo, Grupo.id == MiembroGrupo.grupo_id)
                           .outerjoin(Viaje, Viaje.grupo_id == Grupo.id)
                           .where(MiembroGrupo.usuario_id == yo)).all()
        en_camino = {gid: desde for gid, _, _, desde, _ in filas if estados.get(gid) == "en_camino" and desde is not None}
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
    mensajes, activos = {}, {}
    if filas:
        try:
            from . import chat   # import tardío: chat importa más módulos de la web
            mensajes = chat.ultimo_por_grupo(db, [f[0] for f in filas])
            activos = _conteos_semana(db, [f[0] for f in filas], hoy)
        except Exception:   # noqa: BLE001
            log.exception("ui.sencillo: último mensaje de usuario %s", yo)
            db.rollback()

    def reciente(uids, desde):
        return max((f for u in uids for f, _ in km.get(u, []) if f >= desde), default=NUNCA)

    admins = _nombres_de_admin(db, [f[0] for f in filas if f[1] != "admin" and estados.get(f[0], "sin_ruta") != "en_camino"])
    items = []   # (-actividad 7 días, -fecha, nombre, entrada)
    for gid, rol, nombre, desde, pausado in filas:
        if pausado:   # only the name and «en pausa»: nothing of the group's trip (the others see nothing of the person either)
            items.append((0, 0, nombre.casefold(), {"tipo": "grupo", "grupo_id": gid, "estado": "sin_ruta", "admin": rol == "admin", "puede_elegir": False,
                                                    "pausado": True, "linea": i18n.t("viaje.tarjetita.pausa", idioma)}))
            continue
        estado = estados.get(gid, "sin_ruta")
        ult = reciente(miembros.get(gid, []), desde) if estado == "en_camino" else NUNCA
        if gid in mensajes:
            ult = max(ult, mensajes[gid].date())
        puede = rol == "admin" or estado != "en_camino"   # same rule as `viaje_grupo.puede_elegir`: any member while the group has no active route
        items.append((-activos.get(gid, 0), -ult.toordinal(), nombre.casefold(), {"tipo": "grupo", "grupo_id": gid, "estado": estado, "admin": rol == "admin",
                                                                              "puede_elegir": puede,
                                                                              "linea": linea_grupo(estado, por_grupo.get(gid), idioma),
                                                                              "titular": titular(estado, por_grupo.get(gid), idioma, unidades, False, puede,
                                                                                                 None if rol == "admin" else admins.get(gid))}))
    # Tu viaje is always there (Pedro, 2026-12-20): with no trip in progress it is «sin_ruta» (start one), with or without groups
    ult = max((f for f, _ in km.get(yo, [])), default=NUNCA) if personal == "en_camino" else NUNCA
    estado_personal = personal or "sin_ruta"
    items.append((1, -ult.toordinal(), "", {"tipo": "personal", "estado": estado_personal, "linea": linea_grupo(estado_personal, viaje, idioma, True),
                                                       "titular": titular(estado_personal, viaje, idioma, unidades, True)}))
    items.sort(key=lambda i: i[:3])
    puede_empezar = personal != "en_camino"
    return {"viajes": [i[3] for i in items], "puede_empezar": puede_empezar,
            "nuevo": (["empezar"] if puede_empezar else []) + ["crear", "unirme"]}


def _minuscula(texto: str) -> str:
    """The same phrase starting in lower case (it follows «Ana, »); skips an opening «¿» or «¡»."""
    i = next((k for k, c in enumerate(texto) if c.isalpha()), None)
    return texto if i is None else texto[:i] + texto[i].lower() + texto[i + 1:]


def _numero(km: float, unidad: str) -> tuple[str, float]:
    """The distance to paint (`17`, `0.5`) in the person's unit and its value (to pick singular or plural)."""
    valor = unidades_mod.distance(km, unidad, 1)
    if abs(valor) >= 10:   # the same everywhere: whole from 10 on, one decimal below
        valor = float(round(valor))
    return f"{valor:g}", valor


def titular(estado: str, tarjeta: dict | None, idioma: str = "es", unidad: str = "km", propio: bool = True, admin: bool = False,
            admin_nombre: str | None = None) -> dict:
    """The headline of one trip on Viajes (`ui.sencillo.viajes[].titular`), in parts so the site only paints: {etiqueta (the small label above),
    pre («Te faltan»), pre_n (the same in lower case, to follow the name: «Ana, te faltan»), [cifra («17») and unidad («km»), post («para Dzibilchaltún»)]}.
    Without `cifra` the headline is only `pre`. Pure; `tarjeta` = `ui.viaje` (own) or one of `ui.viajes_grupo`; `unidad` = km | mi. A group with no route says, to a member who is not its
    admin (`admin_nombre` = the admin who has not picked; the caller gives it only to them), «Paty todavía no elige ruta»: the question «where is the group headed?» is not theirs."""
    t = tarjeta or {}
    ruta = t.get("version") or t.get("ruta") or ""
    g = "" if propio else "g_"
    if estado == "en_camino" and ruta:
        regreso = t.get("sentido") == "regreso"
        nombre = ruta
        if t.get("version") and t.get("ruta"):   # the small label is ONE line: «Vuelta a la península · versión caminata» got cut, so it says «· caminata»
            nombre = i18n.t("viaje.titular.caminata_corta", idioma, ruta=t["ruta"])
        et = i18n.t(f"viaje.titular.{g}{'regreso' if regreso else 'camino'}", idioma, ruta=nombre)
        falta = t.get("falta") or {}
        if falta.get("km") is not None and falta.get("lugar"):
            cifra, valor = _numero(falta["km"], unidad)
            pre = i18n.t(f"viaje.titular.{g}falta_{'1' if valor == 1 else 'n'}", idioma)
            return {"etiqueta": et, "pre": pre, "pre_n": _minuscula(pre), "cifra": cifra, "unidad": unidades_mod.label(unidad),
                    "post": i18n.t("viaje.titular.post_otra_vez" if falta.get("repite") else "viaje.titular.post", idioma, lugar=falta["lugar"])}
        return {"etiqueta": et, "pre": et, "pre_n": _minuscula(et)}
    if estado == "llego" and ruta:
        # the walking version goes on its own small line, never in the arrival title; a group's card is labelled with the group's name
        pre = i18n.t(f"viaje.titular.{g}llego", idioma, ruta=t.get("ruta") or ruta)
        marca = t.get("grupo") if not propio and isinstance(t.get("grupo"), str) and t.get("grupo") else i18n.t("viaje.titular.marca", idioma)
        return {"etiqueta": marca, "pre": pre, "pre_n": _minuscula(pre)}
    if propio:
        clave, et = "sin_ruta", "viaje.titular.tu_viaje"
    else:
        clave, et = ("g_sin_ruta_admin" if admin else "g_sin_ruta"), "viaje.titular.del_grupo"
        if admin_nombre:
            clave = "g_sin_ruta_de"
    pre = i18n.t(f"viaje.titular.{clave}", idioma, nombre=admin_nombre or "")
    # «Yolanda todavía no elige ruta» starts with a NAME: lowering its first letter would write «Teresa, yolanda todavía…»
    return {"etiqueta": i18n.t(et, idioma), "pre": pre, "pre_n": pre if clave == "g_sin_ruta_de" else _minuscula(pre)}


def linea_grupo(estado: str, tarjeta: dict | None, idioma: str = "es", propio: bool = False) -> str:
    """La segunda línea de la tarjetita del selector de grupos: «Oaxaca · 42 %» (en camino), «Ya llegaron» («Ya llegaste» si es Tu viaje) o «Sin ruta aún». Pura; texto fijo."""
    if estado == "en_camino" and tarjeta and tarjeta.get("ruta"):
        return i18n.t("viaje.tarjetita.camino", idioma, lugar=tarjeta["ruta"], pct=f"{int(tarjeta.get('pct') or 0)}")
    if propio and estado == "sin_ruta":
        return i18n.t("viaje.tarjetita.sin_viaje", idioma)
    return i18n.t(("viaje.tarjetita.llegaste" if propio else "viaje.tarjetita.llego") if estado == "llego" else "viaje.tarjetita.sin_ruta", idioma)


def linea_hoy(base: dict, viaje: dict | None, de_grupo: list[dict], idioma: str = "es") -> dict | None:
    """`ui.hoy_linea` {texto, estado: toca|descanso|hecho} (V2 de docs/historial/PLAN_VIAJES.md): lo de hoy en una línea para arriba de Viajes.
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
