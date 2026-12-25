"""Primer inicio: lo que Hoy ofrece a quien llega sin nada. Python decide; el sitio solo pinta `ui.primer_inicio` (ver `de`).
También `ui.vacios` (los estados vacíos de las pestañas, ver `vacios`).
Va fuera de la caché de calcular (depende de grupos y avisos, no de la huella)."""
from typing import NamedTuple

from sqlalchemy import exists, or_, select
from sqlalchemy.orm import Session

from . import app_version
from .modelos import ActividadManual, Ajustes, AvisoOculto, DatoGarmin, InBody, MiembroGrupo, SourceDiagnostic, Usuario, Viaje, ahora

AVISO_RELOJ = "paso_reloj"
# skippable step -> the notice (`avisos_ocultos`) that marks it skipped; in the order they are offered. The first one is the phone
# step for everybody: the Garmin tube is deprecated, so nobody is asked to connect it.
SEMANAS_PREGUNTA_RELOJ = 1
SALTOS = {"reloj": AVISO_RELOJ, "plan": "paso_plan", "grupo": "paso_grupo", "inbody": "paso_inbody"}


class Hechos(NamedTuple):
    """Lo que Hoy necesita saber de una persona, leído una vez por petición (`hechos_de`)."""
    grupos: list        # ids de sus grupos
    saltados: set       # `avisos_ocultos` (pasos y avisos que dio por entendidos)
    inbody: bool
    actividad: bool     # tiene al menos una actividad (de Garmin o a mano)
    plan: bool          # tiene plan (ajustes y no «sin plan»)
    tubo: bool          # has (or had) the Garmin tube: only changes the empty state of Progreso
    reloj: bool         # ya mandó datos desde el teléfono (Health Connect / Apple Salud)


def hechos_de(db: Session, u: Usuario, a_mano: list, tiene_plan: bool) -> Hechos:
    """Una consulta por dato (grupos, avisos ocultos, InBody, actividades de Garmin); `a_mano`: sus actividades a mano ya leídas."""
    tipos = set(db.scalars(select(DatoGarmin.tipo).where(DatoGarmin.usuario_id == u.id).distinct()))
    tubo = bool(u.repo_id or u.gh_instalacion or tipos)
    return Hechos(list(db.scalars(select(MiembroGrupo.grupo_id).where(MiembroGrupo.usuario_id == u.id))),
                  set(db.scalars(select(AvisoOculto.aviso_id).where(AvisoOculto.usuario_id == u.id))),
                  _hay(db, InBody.id, InBody.usuario_id == u.id),
                  bool(a_mano) or "actividad" in tipos,
                  tiene_plan, tubo, _datos_de_telefono(db, u))


def _datos_de_telefono(db: Session, u: Usuario) -> bool:
    """¿Ya mandó datos desde el teléfono (un diagnóstico de la subida o una actividad de Health Connect / Apple Salud)? Una sola consulta."""
    algo = or_(exists().where(SourceDiagnostic.usuario_id == u.id),
               exists().where(ActividadManual.usuario_id == u.id, ActividadManual.origen.in_(FUENTES_TELEFONO)))
    return bool(db.scalar(select(algo)))


FUENTES_TELEFONO = ("hc", "apple")
CAMINAR = ("walking", "casual_walking", "speed_walking")   # typeKey de Garmin que no cuentan como entrenar


def entreno(db: Session, u: Usuario, plan: bool) -> bool:
    """¿Tiene Entreno (V1 de docs/historial/PLAN_VIAJES.md)? Con plan, o con alguna actividad que no sea caminar (de Garmin o a mano)."""
    if plan:
        return True
    if _hay(db, ActividadManual.id, ActividadManual.usuario_id == u.id, ActividadManual.tipo != "caminar", ActividadManual.oculta.is_(False)):
        return True
    tipo = DatoGarmin.contenido["activityType"]["typeKey"].as_string()
    return _hay(db, DatoGarmin.id, DatoGarmin.usuario_id == u.id, DatoGarmin.tipo == "actividad", tipo.is_not(None), tipo.not_in(CAMINAR))


def tiene_plan(db: Session, u: Usuario) -> bool:
    return db.get(Ajustes, u.id) is not None and not u.sin_plan


def tiene_tubo(db: Session, u: Usuario) -> bool:
    """Has (or had) the Garmin tube?"""
    return bool(u.repo_id or u.gh_instalacion) or _hay(db, DatoGarmin.id, DatoGarmin.usuario_id == u.id)


def esperando_historial(u: Usuario) -> bool:
    return bool(u.repo_id and u.historial_pendiente)


def _progreso(u: Usuario, hechos: Hechos, pref: str, editable: bool) -> dict:
    """Lo que ofrece Progreso mientras no hay ni una corrida (con corridas el sitio no lo usa). Ya no se ofrece conectar Garmin;
    mientras llega el historial no hay botones."""
    estado = ("sin_garmin" if hechos.tubo else "sin_corridas") if not u.repo_id else "esperando" if esperando_historial(u) else "sin_corridas"
    registrar = f"{pref}/actividad/nueva" if estado != "esperando" and editable else None
    return {"estado": estado, "conectar": None, "registrar": registrar}


def vacios(db: Session, u: Usuario, sin_plan: bool, pref: str = "", editable: bool = True, hechos: Hechos | None = None) -> dict:
    """`ui.vacios`: lo que ofrecen las pestañas fijas cuando están vacías. `pref` = "/a/<id>" cuando un coach ve a su atleta.
    plan: None con plan; si no, {estado: "sin_plan" | "esperando" (falta el historial), armar: url | None (sin botón)}.
    grupos: None al coach (sin pestaña); si no, {crear, invitar}. Que venga es lo que pone la pestaña Grupos, aun sin ningún grupo.
    progreso: {estado: "sin_garmin" | "esperando" | "sin_corridas", conectar: url | None, registrar: url | None}.
    `hechos`: lo ya leído de la persona (`hechos_de`); sin él se lee aquí."""
    hechos = hechos or hechos_de(db, u, manuales(db, u), tiene_plan(db, u))
    plan = None
    if sin_plan:
        plan = {"estado": "esperando" if esperando_historial(u) else "sin_plan",
                "armar": f"{pref}/plan/nuevo" if editable else None}
    grupos = None
    if not pref:
        ids = hechos.grupos
        grupos = {"crear": "/grupos/nuevo", "invitar": f"/grupos/{ids[0]}" if len(ids) == 1 else "/grupos"}   # la liga se crea en la página del grupo
    return {"plan": plan, "grupos": grupos, "progreso": _progreso(u, hechos, pref, editable)}


def _hay(db: Session, columna, *donde) -> bool:
    return db.scalar(select(columna).where(*donde).limit(1)) is not None


def manuales(db: Session, u: Usuario) -> list:
    """Sus actividades a mano (solo para saber si hay alguna)."""
    return list(db.scalars(select(ActividadManual.id).where(ActividadManual.usuario_id == u.id, ActividadManual.oculta.is_(False)).limit(1)))


def _cumplidos(hechos: Hechos) -> dict:
    return {"reloj": hechos.reloj, "plan": hechos.plan, "grupo": bool(hechos.grupos), "inbody": hechos.inbody}


def saltados_ids(saltados: set) -> set:
    """The steps (ids) the person skipped, from their hidden notices."""
    return {paso for paso, aviso in SALTOS.items() if aviso in saltados}


SALTOS_CAMINANTE = {"reloj": AVISO_RELOJ, "viaje": "paso_viaje", "notif": "paso_notif"}
URLS_CAMINANTE = {"reloj": None, "viaje": "#viaje/mio", "notif": "/notificaciones"}


def _pasos_caminante(db: Session, u: Usuario, hechos: Hechos) -> list[dict]:
    """The three steps of someone who walks: connect the watch or the phone, start or join a trip, turn on the notifications. Done = fulfilled
    or skipped (the watch step is the same notice as for everybody)."""
    tiene_viaje = bool(hechos.grupos) or _hay(db, Viaje.id, Viaje.usuario_id == u.id)
    cumplidos = {"reloj": hechos.reloj, "viaje": tiene_viaje, "notif": u.notificaciones is True}
    return [{"id": p, "hecho": cumplidos[p] or aviso in hechos.saltados, "url": URLS_CAMINANTE[p], "saltar": aviso} for p, aviso in SALTOS_CAMINANTE.items()]


def _barras(db: Session, u: Usuario, hechos: Hechos) -> dict:
    """Los 5 primeros pasos (los 5 sellos del pasaporte; la clave del dato se sigue llamando `barras`). Hecho = cumplido o saltado; la cuenta siempre lo está.
    vista: "reloj" (grande: falta conectar el reloj desde el teléfono; sin url: el sitio abre la app o dice que la descargue)
    | "historial" (grande: llega el historial) | "compacta" | "completa" (5 de 5: el sitio solo se despide si ese teléfono la vio
    incompleta). `siguiente`: el paso del botón, en el orden de SALTOS.
    `lista`: los demás pendientes que enlistan las vistas grandes. El plan espera mientras falte el historial.
    `llave`: con qué recuerda el teléfono cuántos sellos vio de esta cuenta.
    Someone with no running plan (none, and none being built while the history arrives) gets THREE steps (`_pasos_caminante`, `total` = 3) and no plan step.
    `total` is how many steps there are (5 for everybody else)."""
    if u.creado and (ahora() - u.creado).days >= SEMANAS_PREGUNTA_RELOJ * 7:   # the big «do you have a watch?» card is for the first week only
        hechos = hechos._replace(saltados=hechos.saltados | {AVISO_RELOJ})
    saltados = hechos.saltados
    cumplidos, espera = _cumplidos(hechos), esperando_historial(u)
    urls = {"reloj": None, "plan": "/plan/nuevo", "grupo": "/grupos", "inbody": "/cuerpo"}
    pasos = [{"id": "cuenta", "hecho": True, "url": None, "saltar": None},
             *({"id": p, "hecho": cumplidos[p] or aviso in saltados, "url": urls[p], "saltar": aviso} for p, aviso in SALTOS.items())]
    caminante = not cumplidos["plan"] and not espera   # no running plan (and none being built): three steps instead of five
    if caminante:
        pasos = _pasos_caminante(db, u, hechos)
    hechos = sum(p["hecho"] for p in pasos)
    pendientes = [p["id"] for p in pasos if not p["hecho"] and not (espera and p["id"] == "plan")]
    vista = "completa" if hechos == len(pasos) else "historial" if espera else "reloj" if "reloj" in pendientes else "compacta"
    siguiente = pendientes[0] if vista in ("reloj", "compacta") else None
    lista = [p for p in pendientes if p != siguiente] if vista in ("reloj", "historial") else []
    from . import sincronizar   # aquí adentro: sincronizar -> tubo
    meses = sincronizar.meses(u, ahora().date()) if vista == "historial" else None
    return {"llave": u.id, "vista": vista, "hechos": hechos, "siguiente": siguiente, "lista": lista, "pasos": pasos, "total": len(pasos),
            "liga": None, "ocultar": "/avisos/ocultar", "meses": meses,
            "tiendas": app_version.store_links()}


def con_fuente(hechos: Hechos) -> bool:
    """¿Tiene alguna fuente de datos conectada (reloj Garmin por el tubo, o el teléfono con Apple Salud / Health Connect)? Sin ninguna, el sitio ofrece
    conectar una y deja una liga chica para anotar a mano; con alguna, anotar a mano solo vive en el menú. Pura."""
    return bool(hechos.tubo or hechos.reloj)


def de(db: Session, u: Usuario, pref: str = "", editable: bool = True, hechos: Hechos | None = None) -> dict:
    """En la cuenta propia: {registrar, sin_actividad, barras} (ver `_barras`); `sin_actividad` = ni una actividad todavía
    (Hoy sin plan esconde sus tarjetas vacías). Con `pref` = "/a/<id>" (un coach ve a su atleta): {registrar, pasos: [{id, url}]},
    la lista de lo que falta, sin reloj ni grupos y vacía si no puede editar. En ambos, `discreto` = el atleta tiene Garmin: Hoy deja un «+»
    chico en una tarjeta en vez del botón grande. `hechos`: lo ya leído de la persona (`hechos_de`); sin él se lee aquí."""
    if not pref:
        hechos = hechos or hechos_de(db, u, manuales(db, u), tiene_plan(db, u))
        return {"registrar": "/actividad/nueva", "discreto": bool(u.repo_id), "con_fuente": con_fuente(hechos),
                "sin_actividad": not hechos.actividad, "barras": _barras(db, u, hechos)}
    if not editable:
        return {"registrar": None, "discreto": bool(u.repo_id), "con_fuente": True, "pasos": []}
    cumplidos = _cumplidos(hechos or hechos_de(db, u, [], tiene_plan(db, u)))
    pasos = [{"id": p, "url": f"{pref}{ruta}"} for p, ruta in (("plan", "/plan/nuevo"), ("inbody", "/cuerpo")) if not cumplidos[p]]
    return {"registrar": f"{pref}/actividad/nueva", "discreto": bool(u.repo_id), "con_fuente": True, "pasos": pasos}
