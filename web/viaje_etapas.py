"""Tu viaje en orden, de una persona (docs/PLAN_VIAJES_EN_ORDEN.md, B2): Baja California como una línea de etapas.

Reuses the tables and the tramo arithmetic of `viaje_estado`: a stage is a route (`viaje.orden.route`), its tramos chain with the same `desde` and a
growing discount, so the km left over from the activity that crosses a finish line are simply the first km of the next stage, with no cap (an ordered
trip has no «leftovers never complete a route»). The order rule is `dashboard/etapas.py`; this module only feeds it what is done.
Done = the person's own stamp for the stage (`clave` «p»), running or walking, won alone or by the personal trip: `hechas`.
Never `async`; nothing here is called for a person without the switch (`viajes_en_orden`) except `apagar`, which hides the trip again."""
import logging
import math
from datetime import date

import sqlalchemy as sa
from sqlalchemy.orm import Session

import viaje as datos_viaje
from dashboard import etapas
from dashboard import viaje as v
from viaje import orden

from . import viaje_estado, viaje_km, viaje_largo, viaje_lugares, viajes_en_orden
from .modelos import Sello, Usuario, Viaje, ViajeTramo

log = logging.getLogger(__name__)
SALIDA_MAX = 200   # most stages one revision can cross (a safety stop; a trip has a handful)


class EtapaCerrada(ValueError):
    """The stage asked for is closed: `terminar` is the stage (base id) to finish first."""

    def __init__(self, terminar: str):
        super().__init__(terminar)
        self.terminar = terminar


def es_orden(viaje: Viaje | None) -> bool:
    return viaje is not None and viaje.pais in orden.TRIPS


def base_de(ruta_id: str) -> str:
    return datos_viaje.ruta_base(ruta_id)


def hechas(db: Session, uid: int, zona: str) -> dict[str, int]:
    """{stage id: times done} from the person's stamps in the zone, won alone or with any group (`clave` «p» or «g<id>»); a walking stamp counts for
    its stage, and the times add up."""
    out: dict[str, int] = {}
    for ruta, idas in db.execute(sa.select(Sello.ruta, Sello.idas).where(Sello.usuario_id == uid, Sello.pais == zona, Sello.idas >= 1)):
        out[base_de(ruta)] = out.get(base_de(ruta), 0) + idas
    return out


def largo_nuevo(zona: str, ruta_id: str, caminando: bool | None = None, solo: bool = True) -> float:
    """What a stage measures: for a person on their own a third of the team length; for a group (`solo` False) the team length, whatever its
    size; half of that walking. Exact float."""
    equipo = next(s["km"] for s in orden.load(zona)["stages"] if s["id"] == base_de(ruta_id))
    return etapas.stage_km(equipo, alone=solo, walking=datos_viaje.es_caminata(ruta_id) if caminando is None else caminando)


def _largo(db: Session, viaje: Viaje, ruta_id: str) -> float:
    """The length a tramo opened on `ruta_id` gets: the lap in progress there keeps the one it started with; otherwise the length of today."""
    _, en_curso, km_ruta = viaje_largo.vuelta_abierta(viaje.pais, viaje_estado._cerrados(db, viaje, ruta_id, "ida"), False)
    return km_ruta if en_curso and km_ruta else largo_nuevo(viaje.pais, ruta_id)


def _abrir(db: Session, viaje: Viaje, uid: int, ruta_id: str, hoy: date, abierto: date | None = None, auto: bool = False,
           repite: bool = False) -> ViajeTramo:
    """Opens a tramo on `ruta_id` after the last one (which must be closed): same `desde`, the discount grows by what was spent, so what was walked
    since stays on the new stage. No cap on leftovers."""
    ant = viaje_estado._ultimo(db, viaje)
    previo_hoy = None
    if viaje.abandonado:
        ant = None
        previo_hoy = sum(km for f, km in viaje_km.de_persona(db, uid, hoy) if f == hoy)
    desde, descuento, previo = v.siguiente_tramo(ant, hoy, previo_hoy, viaje_estado._descuento(db, uid, ant) if ant is not None else None)
    t = ViajeTramo(viaje_id=viaje.id, ruta=ruta_id, usuario_id=viaje.usuario_id or uid, desde=desde, descuento_km=descuento, previo_km=previo,
                   sentido="ida", abierto=abierto or hoy, km_ruta=_largo(db, viaje, ruta_id), auto_inicio=True if auto else None, repite=True if repite else None)
    viaje.ruta, viaje.sentido, viaje.abandonado = ruta_id, "ida", False
    db.add(t)
    db.flush()
    return t


def _a_medias(zona: str, tramos: list[ViajeTramo], done, dejar: str | None = None) -> str | None:
    """The route id of the stage left aside half done (a manual pick left it): the newest closed tramo of a stage not done yet that kept km.
    Never the stage `dejar` (the one being finished)."""
    for t in reversed(tramos):
        base = base_de(t.ruta)
        if not t.cerrado or base == dejar or base in done or orden.zone_of(t.ruta) != zona:
            continue
        mismos = [x for x in tramos if x.cerrado and x.ruta == t.ruta]
        if viaje_largo.previos(zona, mismos, False) > 0.0:
            return t.ruta
    return None


def siguiente(zona: str, tramos: list[ViajeTramo], done, terminada: str) -> str:
    """The route id that starts when `terminada` (a route id) is completed, by the order rule (`etapas.next_stage`); same version as the one
    finished, except the half-done one left aside, which resumes in its own."""
    secuencia = orden.stage_ids(zona)
    aside = _a_medias(zona, tramos, done, base_de(terminada))
    elegida = etapas.next_stage(secuencia, done, base_de(terminada), base_de(aside) if aside else None)
    if aside is not None and elegida == base_de(aside):
        return aside
    return elegida + (datos_viaje.SUFIJO_CAMINATA if datos_viaje.es_caminata(terminada) else "")


def revisar(db: Session, usuario: Usuario, viaje: Viaje, hoy: date, fecha_minima: date | None = None) -> dict | None:
    """The ordered `viaje_estado.revisar`: when the activities cross the finish line of the stage under way, closes it, stamps it with the date of
    the activity that crossed, and opens the next one by the order rule at once, with the km that were left over; if those km cross that one too, again.
    Returns {ruta, fecha, sobrante, etapas: [every stage arrived in this call, in order]} for the last one, or None. Idempotent and safe with two
    requests at once (only the one that closes the tramo counts the arrival)."""
    tramos = viaje_estado._tramos(db, viaje)
    viaje_estado._reparar_cerrados(db, usuario.id, viaje, tramos)
    zona = viaje.pais
    llegadas: list[dict] = []
    done = set(hechas(db, usuario.id, zona))
    for _ in range(SALIDA_MAX):
        t = tramos[-1] if tramos and not tramos[-1].cerrado else None
        ruta = viaje_largo.de_tramo(zona, t, False) if t is not None else None
        if ruta is None:
            break
        if not t.repite and base_de(t.ruta) in done:
            # the stage became done from outside (the group finished it): it closes with no km of its own, so the km walked go to the next stage
            t.km_fijo, t.cerrado = 0.0, True
            viaje.ruta = viaje.sentido = None
            db.flush()
            proxima = siguiente(zona, tramos, done, t.ruta)
            tramos.append(_abrir(db, viaje, usuario.id, proxima, hoy, auto=True, repite=base_de(proxima) in done))
            db.commit()
            continue
        previos = viaje_largo.previos(zona, [x for x in tramos if x.cerrado and x.ruta == ruta["id"]], False)
        acts = viaje_estado._acts(db, usuario.id, t)
        ll = v.llegada(acts, ruta["km"] - previos, t.desde, viaje_km.descuento_de(t, acts))
        if ll is None:
            break
        fecha = max(ll["fecha"], fecha_minima) if fecha_minima is not None and not llegadas else ll["fecha"]
        # km_fijo rounds up, never below the last town of the stage
        gano = db.execute(sa.update(ViajeTramo).where(ViajeTramo.id == t.id, ViajeTramo.cerrado.is_(False))
                          .values(km_fijo=math.ceil((ruta["km"] - previos) * 1000 - 1e-9) / 1000, cerrado=True)).rowcount
        if not gano:   # another request closed it first: it also stamps and opens the next one
            db.rollback()
            break
        db.refresh(t)
        viaje_lugares.sumar_sello(db, usuario.id, zona, ruta["id"], "p", fecha, "ida")
        viaje.ruta = viaje.sentido = None
        done.add(base_de(ruta["id"]))
        proxima = siguiente(zona, tramos, done, ruta["id"])
        db.flush()
        nuevo = _abrir(db, viaje, usuario.id, proxima, hoy, abierto=fecha, auto=True, repite=base_de(proxima) in done)
        tramos.append(nuevo)
        llegadas.append({"ruta": ruta["id"], "fecha": fecha, "sobrante": ll["sobrante"]})
    if llegadas:
        db.commit()
    viaje_lugares.revisar(db, tramos, "p", viaje_largo.de_tramo(zona, tramos[-1], False) if tramos and not tramos[-1].cerrado else None,
                          _km_actual(db, usuario, viaje, tramos), commit=True)
    return {**llegadas[-1], "etapas": [x["ruta"] for x in llegadas]} if llegadas else None


def _km_actual(db: Session, usuario: Usuario, viaje: Viaje, tramos: list[ViajeTramo]) -> float:
    """Km done on the stage under way (the saved ones of earlier tramos of the same route plus the open tramo)."""
    t = tramos[-1] if tramos and not tramos[-1].cerrado else None
    if t is None:
        return 0.0
    previos = viaje_largo.previos(viaje.pais, [x for x in tramos if x.cerrado and x.ruta == t.ruta], False)
    return previos + viaje_estado._km_del_tramo(db, usuario, t)


def _dejar_lo_de_antes(db: Session, usuario: Usuario, viaje: Viaje, zona: str, hoy: date) -> None:
    """Moves the person's trip to another zone: the route under way (of the other trip) is left with its km saved, and the new one starts counting
    from today, as when abandoning. After an arrival (no route under way) nothing is closed: the leftovers pass to the stage chosen."""
    if viaje.ruta is not None:
        if es_orden(viaje):
            _soltar(db, usuario, viaje, hoy)
        else:
            viaje_estado.abandonar(db, usuario, viaje.ruta, hoy)
    viaje.pais = zona
    db.flush()


def _soltar(db: Session, usuario: Usuario, viaje: Viaje, hoy: date) -> None:
    """Leaves the stage under way (km saved in its tramo): the trip is left without a route, as `abandonar` does."""
    revisar(db, usuario, viaje, hoy)
    abierto = viaje_estado.tramo_abierto(db, viaje)
    if abierto is not None:
        viaje_estado._cerrar(db, usuario, viaje, abierto)
    viaje.ruta = viaje.sentido = None
    viaje.abandonado = True
    db.flush()


def dejar(db: Session, usuario: Usuario, pais: str, hoy: date) -> None:
    """The person on an ordered trip chooses a route of another trip: the stage under way is left saved and the trip changes zone."""
    viaje = viaje_estado.viaje_de(db, usuario)
    if not es_orden(viaje) or viaje.pais == pais:
        return
    _soltar(db, usuario, viaje, hoy)
    viaje.pais = pais
    db.commit()


def entrada(db: Session, usuario: Usuario, viaje: Viaje | None, zona: str) -> str:
    """The stage that starts when the person enters the trip without picking one (base id): the one left half done, else the first not done."""
    secuencia = orden.stage_ids(zona)
    done = set(hechas(db, usuario.id, zona))
    tramos = viaje_estado._tramos(db, viaje) if viaje is not None else []
    aside = _a_medias(zona, tramos, done)
    if aside is not None:
        return base_de(aside)
    return next((s for s in secuencia if s not in done), secuencia[0])


def elegir(db: Session, usuario: Usuario, zona: str, ruta: str | None, hoy: date, version: str = "correr") -> dict | None:
    """Starts the ordered trip or changes stage by hand. `ruta` = a stage id (None: the one the order rule gives); `version` «correr» | «caminar»
    (the walking id is `<id>__caminata`). ValueError when the stage does not exist, `EtapaCerrada` when it is closed. Choosing the stage already
    under way in the same version only confirms it. The stage left aside keeps its km and resumes where it was. Returns the arrival that choosing
    caused (km that were already enough) or None."""
    if zona not in orden.TRIPS or (ruta and base_de(ruta) not in orden.stage_ids(zona)):
        raise ValueError("ruta desconocida")
    viaje = viaje_estado.viaje_de(db, usuario)
    if viaje is None:
        viaje = Viaje(usuario_id=usuario.id, pais=zona, ruta=None, desde=hoy)
        db.add(viaje)
        db.flush()
    elif viaje.pais != zona:
        viaje_estado.revisar(db, usuario, hoy)
        _dejar_lo_de_antes(db, usuario, viaje, zona, hoy)
    llegada = revisar(db, usuario, viaje, hoy)
    secuencia = orden.stage_ids(zona)
    base = base_de(ruta) if ruta else entrada(db, usuario, viaje, zona)
    done = set(hechas(db, usuario.id, zona))
    oferta = etapas.offer(secuencia, done, base)
    if oferta.action == "locked":
        raise EtapaCerrada(oferta.finish_first)
    ruta_id = base + (datos_viaje.SUFIJO_CAMINATA if version == "caminar" else "")
    abierto = viaje_estado.tramo_abierto(db, viaje)
    if abierto is not None and abierto.ruta == ruta_id:
        if abierto.auto_inicio:
            abierto.auto_inicio = None   # choosing the stage already under way confirms it
            db.commit()
        return llegada
    if abierto is not None:
        viaje_estado._cerrar(db, usuario, viaje, abierto)
    _abrir(db, viaje, usuario.id, ruta_id, hoy, repite=oferta.action == "repeat")
    db.commit()
    return revisar(db, usuario, viaje, hoy, fecha_minima=hoy) or llegada


def apagar(db: Session, usuario: Usuario, viaje: Viaje) -> None:
    """The switch is off and the trip is on an ordered zone: the app of today must not see it. The stage under way is left saved (its stamps and
    km stay in the same tables) and the trip goes back to the zone of its last ordinary route, without a route (as after abandoning).
    Idempotent; turning the switch on again finds every stage as it was."""
    abierto = viaje_estado.tramo_abierto(db, viaje)
    if abierto is not None:
        viaje_estado._cerrar(db, usuario, viaje, abierto)
    viaje.ruta = viaje.sentido = None
    viaje.abandonado = True
    viaje.pais = next((datos_viaje.buscar_ruta(t.ruta)[0] for t in reversed(viaje_estado._tramos(db, viaje))
                       if orden.zone_of(t.ruta) is None and datos_viaje.buscar_ruta(t.ruta)[0] in datos_viaje.PAISES), datos_viaje.PAISES[0])
    db.commit()


def tiene(usuario: Usuario | None) -> bool:
    return viajes_en_orden.persona_lo_tiene(usuario)


# ---- The state the screen needs (`orden` in GET /api/viaje) ----
def _pueblos(ruta: dict, hechos_km: float) -> list[dict]:
    return [{"id": p["id"], "nombre": p["nombre"], "km": round(p["km"], 1), "dibujo": p["dibujo"], "lon": p["lon"], "lat": p["lat"],
             "pasado": hechos_km + 1e-6 >= p["km"]} for p in ruta["paradas"]]


def _faltan_a(secuencia: list, done, desde: str, hasta: str, restante: float, largos: dict) -> float:
    """Km to reach the stage `hasta` from the one under way (`desde`, with `restante` left): the rest of it plus the full length of every stage
    after it, in order and wrapping around, that the automatic rule would not skip because it is done (all done: every one counts)."""
    total, i = restante, secuencia.index(desde)
    while secuencia[i] != hasta:
        i = (i + 1) % len(secuencia)
        if secuencia[i] not in done or len(done) >= len(secuencia):
            total += largos[secuencia[i]]
    return round(total, 1)


def construir(zona: str, idioma: str, *, activo: bool, propios: list[ViajeTramo], veces: dict, abierto: ViajeTramo | None, km_abierto: float,
               caminar: bool, grupo: bool, largo_nuevo_de, proxima: str, anterior: str | None, cerrados_de) -> dict:
    """One ordered trip as the screen needs it (the same for a person and for a group). `propios` = the tramos of this zone; `veces` = {stage: times
    done}; `abierto` = a tramo of the stage under way (its `km_ruta` is the length) and `km_abierto` = what it has done (a group: all the members);
    `largo_nuevo_de(route id)` = what a stage starting now measures; `proxima` = the stage the next stamp is for; `anterior` = the route id of
    the arrival that opened the stage under way (None when it was chosen); `cerrados_de(route id)` = the closed tramos that count for its lap."""
    secuencia = orden.stage_ids(zona)
    done = set(veces)
    sufijo = datos_viaje.SUFIJO_CAMINATA if caminar else ""
    aside = _a_medias(zona, propios, done)
    etapas_json, largos, restos = [], {}, {}
    for etapa in orden.load(zona)["stages"]:
        sid = etapa["id"]
        en_curso_id = next((x for x in (sid, sid + datos_viaje.SUFIJO_CAMINATA) if abierto is not None and abierto.ruta == x), None)
        cerrados = {rid: cerrados_de(rid) for rid in (sid, sid + datos_viaje.SUFIJO_CAMINATA)}
        guardado = {rid: viaje_largo.previos(zona, ts, grupo) for rid, ts in cerrados.items()}
        rid = en_curso_id or (aside if aside and base_de(aside) == sid else None) or sid + sufijo
        ruta = viaje_largo.de_tramo(zona, abierto, grupo, idioma) if en_curso_id else None
        if ruta is None:
            _, lap, largo = viaje_largo.vuelta_abierta(zona, cerrados[rid], grupo)
            ruta = orden.route(zona, rid, largo if lap and largo else largo_nuevo_de(rid), idioma)
        hecho_km = guardado[rid] + (km_abierto if en_curso_id else 0.0)
        oferta = etapas.offer(secuencia, done, sid)
        estado_etapa = ("en_curso" if en_curso_id else "hecha" if sid in done else "cerrada" if oferta.action == "locked"
                        else "a_medias" if aside and base_de(aside) == sid else "abierta")
        largos[sid], restos[sid] = ruta["km"], max(0.0, ruta["km"] - hecho_km)
        etapas_json.append({
            "id": sid, "nombre": ruta["nombre"], "dato": ruta["dato"], "km": round(ruta["km"], 1), "km_equipo": etapa["km"], "meta": etapa["goal"],
            "estado": estado_etapa, "hecha": sid in done, "veces": veces.get(sid, 0), "accion": oferta.action,
            "terminar_primero": None if oferta.action != "locked" else {
                "id": oferta.finish_first, "nombre": orden.route(zona, oferta.finish_first, None, idioma)["nombre"]},
            "km_hechos": round(hecho_km, 1), "faltan": round(restos[sid], 1), "version_etapa": "caminar" if datos_viaje.es_caminata(rid) else "correr",
            "largos": {"correr": round(largo_nuevo_de(sid), 1), "caminar": round(largo_nuevo_de(sid + datos_viaje.SUFIJO_CAMINATA), 1)},
            "salida": {k: ruta["salida"][k] for k in ("id", "nombre", "lon", "lat", "dibujo")},
            "escena": f"llegada-{ruta['paradas'][-1]['id']}" if sid in done else None,   # the scene of the place it reaches, only once the stage is done
            "pueblos": _pueblos(ruta, hecho_km)})
    actual = base_de(abierto.ruta) if abierto is not None else None
    # A repeat (a stage already done, by hand) is not on the way to the goal: the goal keeps what was done towards it (the half-done stage,
    # else the first one not done) and the card says what is being repeated. A new lap after the whole trip is done stays as it was.
    repite = actual is not None and actual in done and len(done) < len(secuencia)
    if repite:
        proxima = base_de(aside) if aside else next(s for s in secuencia if s not in done)
    piezas_ids = orden.pieces(zona)
    pieza_de = {sid: i for i, ids in enumerate(piezas_ids) for sid in ids}
    for e in etapas_json:
        e["pieza"] = pieza_de[e["id"]]
    metas = [s["id"] for s in orden.load(zona)["stages"] if s["goal"]]
    meta = next((m for m in [*secuencia[secuencia.index(proxima):], *secuencia[:secuencia.index(proxima)]] if m in metas), None)
    nombre_de = {e["id"]: e["nombre"] for e in etapas_json}
    nombre_meta = {e["id"]: e["pueblos"][-1]["nombre"] for e in etapas_json}   # the goal is a place: the town where its stage ends
    llego = abierto is not None and bool(abierto.auto_inicio) and anterior is not None and base_de(anterior) in done
    ultima = {"id": base_de(anterior), "nombre": nombre_de[base_de(anterior)], "meta": base_de(anterior) in metas} if llego else None
    inicio = orden.load(zona)["start"]
    por_id = {e["id"]: e for e in etapas_json}
    repite_de = ({"id": actual, "nombre": por_id[actual]["nombre"], "km_hechos": por_id[actual]["km_hechos"], "km": por_id[actual]["km"]}
                 if repite else None)
    primera_sin_hacer = por_id[proxima]
    empezado = bool(done) or any(e["km_hechos"] > 0 for e in etapas_json)
    retoma = ({"id": proxima, "nombre": primera_sin_hacer["nombre"], "km_hechos": primera_sin_hacer["km_hechos"], "km": primera_sin_hacer["km"],
               "n": secuencia.index(proxima) + 1} if empezado and not activo else None)
    return {
        "pais": zona, "nombre": orden.load(zona)["name"][idioma if idioma == "en" else "es"], "activo": activo, "version": "caminar" if caminar else "correr",
        "ruta_actual": actual, "etapas": etapas_json, "completo": len(done) >= len(secuencia),
        "piezas": [{"etapas": ids, "meta": {"id": ids[-1], "nombre": nombre_meta[ids[-1]]}, "km": round(sum(largos[i] for i in ids), 1)}
                   for ids in piezas_ids],
        "pieza_actual": pieza_de[proxima],
        "hoy": _hoy(zona, etapas_json, piezas_ids, pieza_de[proxima], proxima, repite_de if repite else None) if abierto is not None else None,
        "repite": repite_de if repite else None,
        "retoma": retoma if not activo else None,
        "mapa": {"costa": orden.load(zona)["coast"], "inicio": {"nombre": inicio["name_en"] if idioma == "en" else inicio["name"],
                                                                "lon": inicio["lon"], "lat": inicio["lat"], "dibujo": inicio["drawing"]}},
        "largos": {"correr": round(largo_nuevo_de(proxima), 1), "caminar": round(largo_nuevo_de(proxima + datos_viaje.SUFIJO_CAMINATA), 1)},
        "siguiente_sello": {"id": proxima, "nombre": nombre_de[proxima], "faltan": round(restos[proxima], 1)},
        "siguiente_meta": None if meta is None else {"id": meta, "nombre": nombre_de[meta],
                                                      "faltan": _faltan_a(secuencia, done, proxima, meta, restos[proxima], largos)},
        "ultima_llegada": ultima, "llego_meta": bool(ultima and ultima["meta"])}


def _hoy(zona: str, etapas_json: list, piezas_ids: list, indice: int, actual: str, repite: dict | None = None) -> dict:
    """The Hoy card of the piece the trip is in (the shape of `ui.viaje`, so `VIAJE_HOY` draws it as it is): the line runs from where the piece
    starts to its goal, with its towns; `km` is where the person is in it (the stages before the current one count whole, the current one by what
    it has done) and `base` the km of the earlier pieces, so the phone can remember a run that crossed a goal. Pure data; no queries."""
    ids = piezas_ids[indice]
    por_id = {e["id"]: e for e in etapas_json}
    primera = por_id[ids[0]]["salida"]
    lugares = [{"nombre": primera["nombre"], "km": 0.0, "dibujo": primera["dibujo"], "tipo": "salida"}]
    acumulado, aqui = 0.0, 0.0
    for sid in ids:
        e = por_id[sid]
        for i, p in enumerate(e["pueblos"]):
            fin = i == len(e["pueblos"]) - 1
            lugares.append({"nombre": p["nombre"], "km": round(acumulado + p["km"], 1), "dibujo": p["dibujo"],
                            "tipo": ("fin" if sid == ids[-1] else "sello") if fin else "paso"})
        if sid == actual:
            aqui = acumulado + e["km_hechos"]
        acumulado += e["km"]
    total = round(acumulado, 1)
    lugares[-1]["km"] = total
    visto = max(0.0, min(round(aqui, 1), round(total - 0.1, 1)))
    sigue = next(x for x in lugares[1:] if x["km"] > visto)
    antes = sum(por_id[s]["km"] for ids_ in piezas_ids[:indice] for s in ids_)
    meta = lugares[-1]
    return {"estado": "en_camino", "ruta_id": zona, "ruta": meta["nombre"], "sentido": "ida", "total": total, "lugares": lugares, "zona": zona,
            "km": visto, "pct": round(visto / total * 100, 1), "base": round(antes, 1),
            "falta": {"lugar": sigue["nombre"], "km": round(sigue["km"] - visto, 1), "dibujo": sigue["dibujo"]},
            "orden": {"pieza": indice + 1, "piezas": len(piezas_ids), "meta": {"nombre": meta["nombre"], "km": total},
                      "etapa": {"n": [e["id"] for e in etapas_json].index(actual) + 1, "de": len(etapas_json)},
                      **({"repite": repite} if repite else {})}}


def estado(db: Session, usuario: Usuario, viaje: Viaje | None, hoy: date, idioma: str = "es", zonas: tuple = orden.TRIPS) -> dict:
    """`orden` of GET /api/viaje for a person with the switch on: one entry per ordered trip. Python decides everything the screen paints:
    {viajes: [{pais, nombre, activo, version, ruta_actual, etapas: [{id, nombre, dato, km, km_equipo, meta, estado, hecha, veces, accion,
    terminar_primero, km_hechos, faltan, salida, pueblos}], completo, siguiente_sello: {id, nombre, faltan}, siguiente_meta: {id, nombre, faltan},
    ultima_llegada: {id, nombre, meta}, llego_meta}]}. `estado`: en_curso (under way) | a_medias (left aside with km) | hecha | abierta | cerrada."""
    salida = []
    tramos_todos = viaje_estado._tramos(db, viaje) if viaje is not None else []
    for zona in zonas:
        propios = [t for t in tramos_todos if orden.zone_of(t.ruta) == zona]
        activo = viaje is not None and viaje.pais == zona
        abierto = viaje_estado.tramo_abierto(db, viaje) if activo and viaje.ruta is not None else None
        if abierto is not None:
            caminar = datos_viaje.es_caminata(abierto.ruta)
        elif propios:
            caminar = datos_viaje.es_caminata(propios[-1].ruta)
        else:
            caminar = viaje_km.version_sugerida(db, usuario.id, hoy) == "caminar"
        previa = propios[-2] if len(propios) >= 2 and abierto is not None and propios[-1] is abierto and propios[-2].cerrado else None
        salida.append(construir(
            zona, idioma, activo=activo, propios=propios, veces=hechas(db, usuario.id, zona), abierto=abierto,
            km_abierto=viaje_estado._km_del_tramo(db, usuario, abierto) if abierto is not None else 0.0, caminar=caminar, grupo=False,
            largo_nuevo_de=lambda rid, z=zona: largo_nuevo(z, rid), anterior=previa.ruta if previa is not None else None,
            proxima=base_de(abierto.ruta) if abierto is not None else entrada(db, usuario, viaje, zona),
            cerrados_de=lambda rid, ps=propios: _cerrados_de(ps, rid)))
    return {"viajes": salida}


def tarjeta_hoy(db: Session, usuario: Usuario, viaje: Viaje, hoy: date, idioma: str = "es") -> dict | None:
    """`ui.viaje` of a person on an ordered trip (switch on): the card of the piece under way (`_hoy`); None without the switch or with nothing under way.
    Checks the arrival first, like the screen does."""
    if not tiene(usuario) or viaje.pais not in orden.TRIPS:
        return None
    revisar(db, usuario, viaje, hoy)
    return estado(db, usuario, viaje, hoy, idioma, (viaje.pais,))["viajes"][0]["hoy"]


def _cerrados_de(tramos: list[ViajeTramo], ruta_id: str) -> list[ViajeTramo]:
    """The closed tramos of a route id, in order (from the tramos already read)."""
    return [t for t in tramos if t.cerrado and t.ruta == ruta_id]
