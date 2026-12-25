"""Tu viaje en orden, de un grupo (docs/PLAN_VIAJES_EN_ORDEN.md, B2): the group part of `viaje_etapas`. `viaje_grupo` only delegates here.

Same idea as for a person: a stage is a route, the tramos (one per member) chain with the same `desde` and a growing discount, the km left over
from the activity that crosses a finish line are the first km of the next stage, with no cap. What differs:
- the length is the TEAM length, fixed whatever the size and never multiplied by members; a group left with one member keeps it (also in the next stages);
- done = only what this group did (its closed laps, `terminado`), never what a member did alone or with another group;
- the stamp and the towns of a stage go to the members now in the group (paused included) that have at least one activity counted in it;
- who may change stage by hand follows today's rule: the admin; and any member while the stage was started by the system, in its first days (the km all move)."""
import logging
from datetime import date

import sqlalchemy as sa
from sqlalchemy import select
from sqlalchemy.orm import Session

import viaje as datos_viaje
from dashboard import etapas
from dashboard import viaje as v
from viaje import orden

from . import grupos, viaje_etapas, viaje_km, viaje_largo, viaje_lugares, viajes_en_orden
from .modelos import ChatMensaje, Grupo, Sello, Viaje, ViajeTramo
from .viaje_etapas import EtapaCerrada, SALIDA_MAX, base_de, es_orden

log = logging.getLogger(__name__)
__all__ = ["EtapaCerrada", "es_orden", "revisar", "elegir", "dejar", "apagar", "estado", "puede_elegir", "terminadas"]


def tiene(grupo: Grupo | None) -> bool:
    return viajes_en_orden.grupo_lo_tiene(grupo)


def terminadas(tramos: list[ViajeTramo], zona: str) -> set:
    """The stages (base ids) this group has done: those with a closed lap."""
    return {base_de(t.ruta) for t in tramos if t.terminado and orden.zone_of(t.ruta) == zona}


def veces(db: Session, grupo_id: int, zona: str, tramos: list[ViajeTramo]) -> dict[str, int]:
    """{stage: times the group did it}: the most any member's stamp of this group says (running and walking add up); at least 1 when done."""
    por: dict[str, int] = {}
    for ruta, n in db.execute(select(Sello.ruta, sa.func.max(Sello.idas)).where(Sello.clave == f"g{grupo_id}", Sello.pais == zona, Sello.idas >= 1)
                              .group_by(Sello.ruta)):
        por[base_de(ruta)] = por.get(base_de(ruta), 0) + n
    return {s: max(1, por.get(s, 0)) for s in terminadas(tramos, zona)}


def _largo(zona: str, tramos: list[ViajeTramo], ruta_id: str) -> float:
    """The length a stage opened now gets: the lap under way keeps its own; otherwise the team length of the version (never times members)."""
    cerrados = [t for t in tramos if t.ruta == ruta_id and t.cerrado and not t.terminado]
    _, en_curso, km_ruta = viaje_largo.vuelta_abierta(zona, cerrados, True)
    return km_ruta if en_curso and km_ruta else viaje_etapas.largo_nuevo(zona, ruta_id, solo=False)


def largo_equipo(viaje: Viaje, tramos: list[ViajeTramo], ruta_id: str) -> float:
    return _largo(viaje.pais, tramos, ruta_id)


def _guardar(d, viaje: Viaje, auto_mueve: bool = False, hoy: date | None = None) -> dict[int, ViajeTramo]:
    """Closes every open tramo with the km it has (`auto_mueve`: those the system started, in their first days, close with 0: the km move on).
    {member: its closed tramo}."""
    from .viaje_estado import auto_cambiable
    cerrados: dict[int, ViajeTramo] = {}
    for t in d.tramos:
        if not t.cerrado:
            t.km_fijo = 0.0 if auto_mueve and auto_cambiable(t, hoy) else round(d.km_vivo(t), 3)
            t.cerrado = True
            if t.usuario_id is not None:
                cerrados[t.usuario_id] = t
    return cerrados


def _linea(db: Session, viaje: Viaje, ruta_id: str, vuelta: int) -> None:
    """The ONE chat line of an arrival (not one per member). Same key as the one `avisos.ciudades` writes when the activity is saved, so it is
    written once however many paths report it; it never says anything about choosing a route."""
    ruta = viaje_largo.ruta_en(viaje.pais, ruta_id, None, True, "es")
    en = viaje_largo.ruta_en(viaje.pais, ruta_id, None, True, "en")
    ultima = ruta["paradas"][-1]
    clave = f"grupo:{viaje.grupo_id}:{ruta_id}:ida:v{vuelta}:{ultima['id']}"[:120]
    if db.scalar(select(ChatMensaje.id).where(ChatMensaje.grupo_id == viaje.grupo_id, ChatMensaje.clave == clave)) is None:
        db.add(ChatMensaje(grupo_id=viaje.grupo_id, autor_id=None, tipo="auto", clave=clave,
                           dato={"tipo": "llegada", "url": f"/#juntos/{viaje.grupo_id}/viaje", "lugar": ultima["nombre"], "lugar_en": en["paradas"][-1]["nombre"]}))


def revisar(db: Session, viaje: Viaje, d, hoy: date | None) -> dict | None:
    """The ordered `viaje_grupo._revisar`: when the group's km cross the finish line of the stage under way, the lap closes (the crossing activity
    is trimmed, the rest of everybody's km stay for the next stage), the stamp goes to the members that qualify and the next stage opens at once by
    the order rule for the members in the group, with their leftovers; if those cross it too, again. `d` (`_Datos`) is refreshed. Returns
    {ruta, fecha, etapas: [every stage arrived in this call]} for the last one, or None. Idempotent; the row is locked while it counts."""
    from . import viaje_grupo as vg
    llegadas: list[dict] = []
    for _ in range(SALIDA_MAX):
        if viaje.ruta is None or vg._cruce(viaje, d) is None:
            break
        db.flush()
        bloq = db.scalar(select(Viaje).where(Viaje.id == viaje.id).with_for_update().execution_options(populate_existing=True))
        d.tramos = d.leer_tramos(db, bloq)
        cr = vg._cruce(bloq, d) if bloq.ruta is not None else None
        if cr is None:
            break
        zona, ruta_id, gid = bloq.pais, bloq.ruta, bloq.grupo_id
        lap = vg._de_la_ruta(d.tramos, ruta_id, "ida")
        viaje_lugares.revisar(db, d.tramos, f"g{gid}", cr["ruta"], sum(d.km_vivo(t) for t in lap), miembros=lambda: vg._miembros_desde(db, gid))
        vuelta = min(t.id for t in lap)
        km_de: dict[int, float] = {}
        ultimo: dict[int, ViajeTramo] = {}
        for t in lap:
            if not t.cerrado:
                t.km_fijo, t.cerrado = cr["aportes"].get(t.id, 0.0), True
            t.terminado = True
            if t.usuario_id is not None:
                km_de[t.usuario_id] = km_de.get(t.usuario_id, 0.0) + (t.km_fijo or 0.0)
                ultimo[t.usuario_id] = t
        fecha = cr["fecha"] or hoy or bloq.desde
        bloq.ruta = bloq.sentido = None
        bloq.llegada = fecha
        miembros = vg._miembros_desde(db, gid)
        nombre = db.get(Grupo, gid).nombre
        for u, km in km_de.items():   # no minimum km, but at least one activity counted in this stage, and in the group now (paused too)
            if km > 0 and u in miembros:
                viaje_lugares.sumar_sello(db, u, zona, ruta_id, f"g{gid}", fecha, "ida", nombre=nombre)
        db.flush()
        _linea(db, bloq, ruta_id, vuelta)
        tramos = d.leer_tramos(db, bloq)
        done = terminadas(tramos, zona)
        proxima = viaje_etapas.siguiente(zona, tramos, done, ruta_id)
        activos = [u.id for m, u in grupos.miembros_de(db, gid) if not m.pausado]
        faltan = [u for u in activos if u not in d.acts]
        if faltan:
            d.acts.update(viaje_km.de_personas(db, faltan, min([ultimo[u].desde for u in faltan if u in ultimo] or [hoy or fecha])))
        largo = _largo(zona, tramos, proxima)
        hoy_ = hoy or fecha
        for u in activos:
            ant = ultimo.get(u)
            if ant is not None:
                desde, descuento, previo = v.siguiente_tramo(ant, hoy_, None, d.gastado(ant))
            else:
                desde, descuento, previo = hoy_, 0.0, sum(km for f, km in d.acts.get(u, []) if f == hoy_) or None
            db.add(ViajeTramo(viaje_id=bloq.id, ruta=proxima, usuario_id=u, desde=desde, descuento_km=descuento, previo_km=previo, sentido="ida",
                              abierto=fecha, km_ruta=largo, auto_inicio=True, repite=True if base_de(proxima) in done else None))
        bloq.ruta, bloq.sentido, bloq.abandonado = proxima, "ida", False
        db.flush()
        d.tramos = d.leer_tramos(db, bloq)
        viaje = bloq
        llegadas.append({"ruta": ruta_id, "fecha": fecha})
    return {**llegadas[-1], "etapas": [x["ruta"] for x in llegadas]} if llegadas else None


def entrada(db: Session, viaje: Viaje | None, zona: str) -> str:
    """The stage a group enters the trip on when nobody picks one: the one left half done, else the first not done."""
    secuencia = orden.stage_ids(zona)
    tramos = d_tramos(db, viaje)
    done = terminadas(tramos, zona)
    aside = viaje_etapas._a_medias(zona, tramos, done)
    return base_de(aside) if aside else next((s for s in secuencia if s not in done), secuencia[0])


def d_tramos(db: Session, viaje: Viaje | None) -> list[ViajeTramo]:
    return [] if viaje is None else list(db.scalars(select(ViajeTramo).where(ViajeTramo.viaje_id == viaje.id).order_by(ViajeTramo.id)))


def elegir(db: Session, grupo_id: int, zona: str, ruta: str | None, hoy: date, version: str = "correr", ahora=None) -> None:
    """Starts the group's ordered trip or changes stage by hand (who may is decided by the caller: `puede_elegir`). `ruta` = a stage id (None: the one the
    order rule gives). ValueError for an unknown stage, `EtapaCerrada` for a closed one. The stage already under way only confirms. A stage left
    aside keeps its km and resumes; one the system started in the last days gives all its km to the new one. Never writes a «chose the route» line."""
    from . import viaje_grupo as vg
    if zona not in orden.TRIPS or (ruta and base_de(ruta) not in orden.stage_ids(zona)):
        raise ValueError("ruta desconocida")
    viaje = vg.viaje_de(db, grupo_id, bloquear=True)
    if viaje is None:
        viaje = Viaje(grupo_id=grupo_id, pais=zona, ruta=None, desde=hoy)
        db.add(viaje)
        db.flush()
    d = vg._Datos(db, viaje, grupo_id)
    if viaje.pais != zona:   # another trip: its route under way is left saved, the group starts counting here from today
        _guardar(d, viaje)
        viaje.ruta = viaje.sentido = None
        viaje.abandonado = True
        viaje.pais = zona
        db.flush()
        d = vg._Datos(db, viaje, grupo_id)
    revisar(db, viaje, d, hoy)
    secuencia = orden.stage_ids(zona)
    base = base_de(ruta) if ruta else entrada(db, viaje, zona)
    done = terminadas(d.tramos, zona)
    oferta = etapas.offer(secuencia, done, base)
    if oferta.action == "locked":
        raise EtapaCerrada(oferta.finish_first)
    ruta_id = base + (datos_viaje.SUFIJO_CAMINATA if version == "caminar" else "")
    if viaje.ruta == ruta_id:
        for t in d.tramos:
            if not t.cerrado:
                t.auto_inicio = False   # choosing the stage under way confirms it
        db.flush()
        return
    seguir = _guardar(d, viaje, auto_mueve=True, hoy=hoy)
    miembros = grupos.miembros_de(db, grupo_id)
    activos = [u.id for m, u in miembros if not m.pausado]
    suyos = vg._hoys(db, activos, hoy, ahora)
    if not seguir and viaje.ruta is None and not viaje.abandonado:   # after an arrival (not after leaving a trip): each one's last tramo carries
        seguir = vg._tras_llegar(db, d, activos)
    inicios = vg._inicio_semana(db, miembros, activos, suyos)
    con_historia = {t.usuario_id for t in d.tramos}
    hechos = vg._km_de_hoy(db, {u: suyos[u] for u in activos if u not in seguir and u in con_historia})
    largo = _largo(zona, d.tramos, ruta_id)
    for u in activos:
        ant = seguir.get(u)
        if ant is None and u not in con_historia:
            desde, descuento, previo = inicios[u], 0.0, None
        else:
            desde, descuento, previo = v.siguiente_tramo(ant, suyos[u], hechos.get(u, 0.0), d.gastado(ant) if ant is not None else None)
        db.add(ViajeTramo(viaje_id=viaje.id, ruta=ruta_id, usuario_id=u, desde=desde, descuento_km=descuento, previo_km=previo, sentido="ida",
                          abierto=suyos[u], km_ruta=largo, repite=True if oferta.action == "repeat" else None))
    viaje.ruta, viaje.sentido, viaje.abandonado = ruta_id, "ida", False
    db.flush()
    revisar(db, viaje, vg._Datos(db, viaje, grupo_id), hoy)


def dejar(db: Session, grupo_id: int, pais: str) -> None:
    """The group on an ordered trip picks a route of another trip: the stage under way is left with its km saved and the trip changes zone."""
    from . import viaje_grupo as vg
    viaje = vg.viaje_de(db, grupo_id, bloquear=True)
    if viaje is None or not es_orden(viaje) or viaje.pais == pais:
        return
    _guardar(vg._Datos(db, viaje, grupo_id), viaje)
    viaje.ruta = viaje.sentido = None
    viaje.abandonado = True
    viaje.pais = pais
    db.flush()


def apagar(db: Session, viaje: Viaje) -> None:
    """The group's switch is off and its trip is on an ordered zone: the app of today must not see it. The stage under way is left saved and the trip
    goes back to the first zone of today, without a route (as after abandoning). Nothing is lost: stamps, km and laps stay as they were."""
    from . import viaje_grupo as vg
    _guardar(vg._Datos(db, viaje, viaje.grupo_id), viaje)
    viaje.ruta = viaje.sentido = None
    viaje.abandonado = True
    viaje.pais = datos_viaje.PAISES[0]
    db.commit()


def puede_elegir(admin: bool, viaje: Viaje | None, tramos: list[ViajeTramo], hoy: date) -> bool:
    """Who changes stage: the admin; any member while no stage is under way, and while the stage under way was started by the system and its first
    days have not passed (today's rule, `viaje_grupo.puede_elegir`)."""
    from .viaje_estado import auto_cambiable
    return admin or viaje is None or viaje.ruta is None or any(auto_cambiable(t, hoy) for t in tramos if not t.cerrado)


def estado(db: Session, viaje: Viaje | None, d, usuario, admin: bool, hoy: date, idioma: str = "es", zonas: tuple = orden.TRIPS) -> dict:
    """`orden` of the group's trip: the shape of a person's (`viaje_etapas.estado`) plus, in each trip, `puede_elegir` (the viewer may change stage
    now), `mueve` (changing the stage by hand now moves ALL the km of the one under way to the new one: the system started it in the last days; else
    they stay saved in it) and, for a member who entered the group after the stage began, `entraste` = {etapa, de, destino}; `miembros` = [{nombre, km,
    yo}] with what each member has done in the stage under way (blocked people go without a name)."""
    from . import viaje_grupo as vg
    from .viaje_estado import auto_cambiable
    salida = []
    for zona in zonas:
        tramos = [t for t in d.tramos if orden.zone_of(t.ruta) == zona]
        activo = viaje is not None and viaje.pais == zona
        en_zona = activo and viaje.ruta is not None
        lap = vg._de_la_ruta(tramos, viaje.ruta, "ida") if en_zona else []
        abiertos = [t for t in lap if not t.cerrado]
        abierto = abiertos[-1] if abiertos else (lap[-1] if lap else None)
        caminar = datos_viaje.es_caminata(viaje.ruta) if en_zona else datos_viaje.es_caminata(tramos[-1].ruta) if tramos else False
        previos = [t for t in tramos if t.terminado and (t.ruta != viaje.ruta if en_zona else True)]
        auto = en_zona and any(t.auto_inicio for t in abiertos)
        total_km = sum(d.km_vivo(t) for t in abiertos)   # the saved km of the closed tramos come from `construir`
        item = viaje_etapas.construir(
            zona, idioma, activo=activo, propios=tramos, veces=veces(db, viaje.grupo_id, zona, tramos) if viaje is not None else {},
            abierto=abierto if en_zona else None, km_abierto=total_km if en_zona else 0.0, caminar=caminar, grupo=True,
            largo_nuevo_de=lambda rid, z=zona: viaje_etapas.largo_nuevo(z, rid, solo=False),
            anterior=previos[-1].ruta if auto and previos else None,
            proxima=base_de(viaje.ruta) if en_zona else entrada(db, viaje, zona) if viaje is not None else orden.stage_ids(zona)[0],
            cerrados_de=lambda rid, ts=tramos: [t for t in ts if t.cerrado and not t.terminado and t.ruta == rid])
        por: dict[int, float] = {}
        for t in lap:
            por[t.usuario_id] = por.get(t.usuario_id, 0.0) + d.km_vivo(t)
        activos = {u.id: u for m, u in d.miembros if not m.pausado}
        item["miembros"] = [{"nombre": grupos.nombre_de(activos[uid]) if uid not in d.ocultos else None, "km": round(km, 1), "yo": uid == usuario.id}
                            for uid, km in sorted(por.items(), key=lambda x: (grupos.nombre_de(activos[x[0]]).casefold() if x[0] in activos else "~", x[0]))
                            if uid in activos]
        item["puede_elegir"] = puede_elegir(admin, viaje, tramos, hoy)
        item["mueve"] = en_zona and any(auto_cambiable(t, hoy) for t in abiertos)
        etapa_ahora = next((e for e in item["etapas"] if e["id"] == item["ruta_actual"]), None)
        if en_zona and etapa_ahora is not None and vg._joined_late(lap, usuario.id):
            n = [e["id"] for e in item["etapas"]].index(etapa_ahora["id"]) + 1
            item["entraste"] = {"etapa": n, "de": len(item["etapas"]), "destino": etapa_ahora["pueblos"][-1]["nombre"]}
        salida.append(item)
    return {"viajes": salida}
