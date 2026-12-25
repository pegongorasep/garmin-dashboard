"""Tu viaje personal: empezar, cambiar de ruta, abandonarla y detectar la llegada (lógica; las rutas HTTP están en `viaje.py`).
Cada ruta se hace en un `sentido` (ida o regreso) y sus km se guardan aparte en cada uno.
La llegada se detecta al abrir (`revisar`): es idempotente, pues sale de las actividades y de filas con restricción única."""
import logging
from datetime import date, timedelta

import sqlalchemy as sa
from sqlalchemy.orm import Session

import viaje as datos_viaje
from dashboard import i18n
from dashboard import vestuario as vestuario_motor
from dashboard import viaje as v

from viaje import orden

from . import perfil, premios, tubo, vestuario, viaje_etapas, viaje_km, viaje_largo, viaje_lugares, viaje_niveles, viajes_en_orden
from .modelos import PasoLugar, Sello, Viaje, ViajeTramo, Usuario

log = logging.getLogger(__name__)
# Auto-start of the next route when nobody chooses (the day thresholds live ONLY here). After an arrival, the next route starts by itself once
# this many FULL local days have passed without a choice (arrival on day D: full days D+1 and D+2, so it starts on D+3).
AUTO_DIAS_PERSONAL = 2
AUTO_DIAS_GRUPO = 3
AUTO_CAMBIO_DIAS = 7   # changing an auto-started route within this many days of its start moves ALL its km to the newly chosen route
AUTO_AVISO_DIAS = AUTO_CAMBIO_DIAS    # how long Hoy keeps saying (as long as the change is allowed) «we started the trip for you»
LISTA_RESUMEN = 6      # lines the «you won N things while away» card lists before «and N more»
AVISO_HOY = "viaje_hoy"   # `avisos_ocultos`: dijo «Ahora no» a la invitación de Hoy


def viaje_de(db: Session, usuario: Usuario) -> Viaje | None:
    viaje = db.scalar(sa.select(Viaje).where(Viaje.usuario_id == usuario.id))
    if viaje is not None and viaje.pais in orden.TRIPS and not viajes_en_orden.persona_lo_tiene(usuario):
        viaje_etapas.apagar(db, usuario, viaje)   # the switch is off: the app of today must not see the ordered trip (nothing is lost)
    return viaje


def _ultimo(db: Session, viaje: Viaje) -> ViajeTramo | None:
    return db.scalar(sa.select(ViajeTramo).where(ViajeTramo.viaje_id == viaje.id).order_by(ViajeTramo.id.desc()))


def auto_cambiable(t: ViajeTramo | None, hoy: date) -> bool:
    """True while an auto-started route may still be changed losslessly (`AUTO_CAMBIO_DIAS` after it was opened)."""
    return t is not None and bool(t.auto_inicio) and not t.cerrado and t.abierto is not None and (hoy - t.abierto).days <= AUTO_CAMBIO_DIAS


def tramo_abierto(db: Session, viaje: Viaje) -> ViajeTramo | None:
    t = _ultimo(db, viaje)
    return t if t is not None and not t.cerrado else None


def _tramos(db: Session, viaje: Viaje) -> list[ViajeTramo]:
    return list(db.scalars(sa.select(ViajeTramo).where(ViajeTramo.viaje_id == viaje.id).order_by(ViajeTramo.id)))


def sentido_de(t: ViajeTramo | Viaje) -> str:
    """El sentido de un tramo; los de antes no lo tienen y son de ida."""
    return t.sentido or "ida"


def _en_sentido(sentido: str):
    return sa.func.coalesce(ViajeTramo.sentido, "ida") == sentido


def rutas_inscritas(db: Session, viaje: Viaje | None, sentido: str | None = None) -> set:
    """Las rutas a las que esta persona se ha inscrito (tiene un tramo; no se borran al cambiar de ruta ni al repetirla). Con `sentido`,
    solo las que ha empezado así."""
    if viaje is None:
        return set()
    de = [ViajeTramo.viaje_id == viaje.id] + ([_en_sentido(sentido)] if sentido else [])
    return set(db.scalars(sa.select(ViajeTramo.ruta).where(*de).distinct()))


def puede_regreso(db: Session, usuario_id: int, pais: str, ruta: dict) -> bool:
    """El regreso se abre al terminar la ida de esa ruta (sello personal); las rutas de vuelta completa no lo tienen."""
    if not v.tiene_regreso(datos_viaje.cargar(pais)["inicio"]["id"], ruta):
        return False
    return db.scalar(sa.select(Sello.id).where(Sello.usuario_id == usuario_id, Sello.ruta == ruta["id"], Sello.clave == "p",
                                               Sello.idas >= 1)) is not None


def _descuento(db: Session, usuario_id: int, t: ViajeTramo) -> float:
    """The discount of a tramo that can still be spent and is inherited by the next one (see `viaje_km.gastado_de`)."""
    return viaje_km.gastado_de(t, _acts(db, usuario_id, t))


def _acts(db: Session, usuario_id: int, t: ViajeTramo) -> list:
    """Las actividades que pueden contar en un tramo: desde su fecha y sin lo que ya estaba hecho ese día al abrirlo."""
    return v.sin_previo(viaje_km.de_persona(db, usuario_id, t.desde), t.desde, t.previo_km)


def km_de_semana(db: Session, usuario: Usuario, ini: date, fin: date) -> float:
    """Km que sumaron al viaje personal entre `ini` y `fin` (inclusive): lo del último tramo (sin lo anterior a su inicio ni lo que ya estaba
    hecho al abrirlo), a 1 decimal. 0 sin viaje. Una consulta de actividades más la del viaje."""
    viaje = viaje_de(db, usuario)
    ult = _ultimo(db, viaje) if viaje is not None else None
    if ult is None:
        return 0.0
    acts = _acts(db, usuario.id, ult)
    descuento = viaje_km.descuento_de(ult, acts)   # km spent on the trips before this one: they eat the EARLIEST km of the tramo

    def hasta(dia: date) -> float:
        return max(0.0, sum(km for f, km in acts if f <= dia) - descuento)

    return round(hasta(fin) - hasta(ini - timedelta(days=1)), 1)


def _tramo_nuevo(db: Session, viaje: Viaje, usuario_id: int, ruta: str, hoy: date, sentido: str = "ida") -> ViajeTramo:
    """The tramo that choosing `ruta` today opens (NOT added to the session): where it starts counting, what it inherits and how the leftovers
    split into `traido_km` (on the route) and `retenido_km` (kept saved). The one arithmetic of `_abrir` and of the preview `previa_cambio`."""
    ant = _ultimo(db, viaje)
    previo_hoy = None
    if viaje.abandonado:
        ant = None
        previo_hoy = sum(km for f, km in viaje_km.de_persona(db, usuario_id, hoy) if f == hoy)
    desde, descuento, previo = v.siguiente_tramo(ant, hoy, previo_hoy, _descuento(db, usuario_id, ant) if ant is not None else None)
    km_ruta = _km_ruta_nuevo(db, viaje, ruta, sentido)
    t = ViajeTramo(viaje_id=viaje.id, ruta=ruta, usuario_id=viaje.usuario_id or usuario_id, desde=desde, descuento_km=descuento,
                   previo_km=previo, sentido=sentido, abierto=hoy, km_ruta=km_ruta)
    if ant is not None:
        # leftovers never complete the route they are applied to: the part that does not fit stays saved for the next one
        ruta_datos = viaje_largo.de_tramo(viaje.pais, t, False)
        sobra = v.km_tramo(_acts(db, usuario_id, t), t.desde, t.descuento_km)
        if ruta_datos is not None and sobra > 0:
            t.traido_km, t.retenido_km = v.tope_sobrante(sobra, ruta_datos["km"], _previos(db, viaje, ruta_datos, sentido))
    return t


def _km_ruta_nuevo(db: Session, viaje: Viaje, ruta: str, sentido: str) -> float | None:
    """The length a tramo opened on `ruta` gets: the one of the lap already in progress there (what was walked belongs to that trip; null = a
    trip from before the levels) or, with no lap in progress, what the catalog says today."""
    _, en_curso, km_ruta = viaje_largo.vuelta_abierta(viaje.pais, _cerrados(db, viaje, ruta, sentido), False)
    if en_curso:
        return km_ruta
    datos = datos_viaje.ruta_de(viaje.pais, ruta)
    return None if datos is None else datos["km"]


def _abrir(db: Session, viaje: Viaje, usuario_id: int, ruta: str, hoy: date, sentido: str = "ida") -> ViajeTramo:
    """Tramo nuevo. Tras abandonar, empieza hoy y sin lo ya hecho hasta este momento: lo corrido sin ruta (o en la que se dejó) no cuenta.
    Si no, y hubo uno antes, sigue su `desde` y su descuento más lo ya gastado: así pasa lo que sobra a la ruta siguiente y no se pierde
    una corrida que Garmin mandó tarde."""
    t = _tramo_nuevo(db, viaje, usuario_id, ruta, hoy, sentido)
    viaje.abandonado = False
    viaje.sentido = sentido
    db.add(t)
    db.flush()
    return t


def _llego(viaje: Viaje | None) -> bool:
    """The trip finished its route and nothing was chosen after (not abandoned): the person is on the «llegaste» screen."""
    return viaje is not None and viaje.ruta is None and not viaje.abandonado


def previa_cambio(db: Session, usuario: Usuario, ruta_id: str, hoy: date, sentido: str = "ida") -> dict | None:
    """Change mode (a route the system started, still swappable): what the person would have on `ruta_id` if they chose it today, {km: what
    it starts with, guardados: the part kept saved}. Read-only, and the same arithmetic as `elegir` + `_abrir` (the auto tramo closes with 0 km
    and the next one inherits everything walked since its `desde`). None when it does not apply."""
    viaje = viaje_de(db, usuario)
    abierto = tramo_abierto(db, viaje) if viaje is not None else None
    datos = datos_viaje.ruta_de(viaje.pais, ruta_id) if viaje is not None else None
    if abierto is None and datos is not None and _llego(viaje):
        # after an arrival: the leftovers walked since the finish line (plus the ones kept saved) go to the route chosen; the same `_abrir` arithmetic
        ult = _ultimo(db, viaje)
        if ult is not None and ult.ruta == ruta_id and sentido_de(ult) == sentido and sobrante(db, usuario) >= datos["km"]:
            return None   # `elegir` does not repeat the route just finished with that much left over: nothing is promised for it
        t = _tramo_nuevo(db, viaje, usuario.id, ruta_id, hoy, sentido)
        usado = round(_previos(db, viaje, viaje_largo.de_tramo(viaje.pais, t, False), sentido) + (t.traido_km or 0.0), 1)
        return {"km": usado, "guardados": round(t.retenido_km or 0.0, 1)} if usado > 0 else None
    if abierto is None or datos is None or not auto_cambiable(abierto, hoy) or (abierto.ruta == ruta_id and sentido_de(abierto) == sentido):
        return None
    nuevo = ViajeTramo(viaje_id=viaje.id, ruta=ruta_id, usuario_id=viaje.usuario_id or usuario.id, desde=abierto.desde, previo_km=abierto.previo_km,
                       descuento_km=_descuento(db, usuario.id, abierto), sentido=sentido, abierto=hoy,
                       km_ruta=_km_ruta_nuevo(db, viaje, ruta_id, sentido))   # never added to the session
    sobra = v.km_tramo(_acts(db, usuario.id, nuevo), nuevo.desde, nuevo.descuento_km)
    datos = viaje_largo.de_tramo(viaje.pais, nuevo, False)
    previos = _previos(db, viaje, datos, sentido)
    usado, guardados = v.tope_sobrante(sobra, datos["km"], previos)
    return {"km": round(previos + usado, 1), "guardados": round(guardados, 1)}


def empezar(db: Session, usuario: Usuario, pais: str, ruta: str, hoy: date) -> Viaje:
    """Empieza el viaje (cuentan las actividades de `hoy` en adelante). ValueError si ya empezó o la ruta no existe."""
    if viaje_de(db, usuario) is not None:
        raise ValueError("ya empezó")
    if datos_viaje.ruta_de(pais, ruta) is None:
        raise ValueError("ruta desconocida")
    viaje = Viaje(usuario_id=usuario.id, pais=pais, ruta=ruta, desde=hoy)
    db.add(viaje)
    db.flush()
    _abrir(db, viaje, usuario.id, ruta, hoy)
    db.commit()
    return viaje


def _previos(db: Session, viaje: Viaje, ruta: dict, sentido: str) -> float:
    """Km que esta persona ya llevaba en esta ruta y sentido en tramos cerrados (al cambiar de ruta y volver, continúa ahí)."""
    return viaje_largo.previos(viaje.pais, _cerrados(db, viaje, ruta["id"], sentido), False)


def _cerrados(db: Session, viaje: Viaje, ruta: str, sentido: str) -> list[ViajeTramo]:
    """The closed tramos of a route and direction, in order."""
    return list(db.scalars(sa.select(ViajeTramo).where(ViajeTramo.viaje_id == viaje.id, ViajeTramo.ruta == ruta, _en_sentido(sentido),
                                                       ViajeTramo.cerrado.is_(True)).order_by(ViajeTramo.id)))


def _km_del_tramo(db: Session, usuario: Usuario, t: ViajeTramo) -> float:
    """Solo los km del tramo (sin los previos de la ruta)."""
    acts = _acts(db, usuario.id, t)
    return v.km_tramo(acts, t.desde, viaje_km.descuento_de(t, acts), t.km_fijo)


def _cerrar(db: Session, usuario: Usuario, viaje: Viaje, t: ViajeTramo) -> None:
    """Deja una ruta sin terminarla: guarda sus km, siempre antes de la meta (a 10 m o menos `previos` la daría por hecha y al volver se
    empezaría de cero)."""
    km = _km_del_tramo(db, usuario, t)
    ruta = viaje_largo.de_tramo(viaje.pais, t, False)
    if ruta is not None:
        km = min(km, max(0.0, ruta["km"] - _previos(db, viaje, ruta, sentido_de(t)) - 0.011))
    t.km_fijo = round(km, 3)
    t.cerrado = True


def km_actual(db: Session, usuario: Usuario, viaje: Viaje) -> float:
    """Km en la ruta en curso: lo de tramos anteriores de esa misma ruta y sentido más lo del tramo abierto."""
    t = tramo_abierto(db, viaje)
    if t is None:
        return 0.0
    ruta = viaje_largo.de_tramo(viaje.pais, t, False)
    previos = _previos(db, viaje, ruta, sentido_de(t)) if ruta else 0.0
    return previos + _km_del_tramo(db, usuario, t)


def km_por_ruta(db: Session, usuario: Usuario, viaje: Viaje, rutas: list, sentido: str = "ida") -> dict:
    """Avance guardado en cada ruta en ese sentido ({id: km}): lo de sus tramos cerrados y, en la ruta en curso, también el tramo abierto."""
    abierto = tramo_abierto(db, viaje)
    if abierto is not None and sentido_de(abierto) != sentido:
        abierto = None
    out = {}
    for r in rutas:
        out[r["id"]] = _previos(db, viaje, r, sentido) + (
            _km_del_tramo(db, usuario, abierto) if abierto is not None and abierto.ruta == r["id"] else 0.0)
    return out


def rutas_vigentes(db: Session, viaje: Viaje | None, pais: str, rutas: list, idioma: str = "es") -> list:
    """The routes of the picker as this person's trips measure them: a route with a lap in progress here (saved km or open) keeps the length that
    lap started with (it may not be the catalog's), with the same `nivel`. The rest are the catalog ones. Walking and running versions alike."""
    if viaje is None:
        return rutas
    tramos = _tramos(db, viaje)
    salida = []
    for r in rutas:
        propios = [t for t in tramos if t.ruta == r["id"] and sentido_de(t) == "ida"]
        abierto = next((t for t in propios if not t.cerrado), None)
        if abierto is not None:
            km_ruta, en_curso = abierto.km_ruta, True
        else:
            _, en_curso, km_ruta = viaje_largo.vuelta_abierta(pais, [t for t in propios if t.cerrado], False)
        vigente = viaje_largo.ruta_en(pais, r["id"], km_ruta, False, idioma) if en_curso else None
        salida.append({**vigente, "nivel": r.get("nivel")} if vigente is not None else r)
    return salida


def ultima_ruta(db: Session, viaje: Viaje) -> tuple[str | None, str]:
    """(ruta, sentido) del último tramo: la ruta en curso o la que acaba de terminarse (si no se abandonó)."""
    t = _ultimo(db, viaje)
    return (t.ruta, sentido_de(t)) if t is not None else (None, "ida")


def elegir(db: Session, usuario: Usuario, ruta: str, hoy: date, sentido: str = "ida") -> dict | None:
    """Cambia de ruta o de sentido (o elige la siguiente tras llegar o tras abandonar). El avance de la anterior se guarda en su tramo.
    ValueError si la ruta no existe o se pide un regreso que aún no está abierto. Devuelve la llegada si con los km que sobraban la ruta se
    completó al elegirla (`revisar`, con el sello fechado hoy), si no None. Elegir otra vez la ruta que se acaba de terminar, si lo que sobró
    ya alcanza para otra vuelta (doble toque, o «Hacer la ida» sobre la pantalla de «llegaste»), no la repite: no gasta en silencio esos km."""
    viaje = viaje_de(db, usuario)
    datos = datos_viaje.ruta_de(viaje.pais, ruta) if viaje is not None else None
    if datos is None or sentido not in v.SENTIDOS:
        raise ValueError("ruta desconocida")
    revisar(db, usuario, hoy)   # primero: la ida que se acaba de terminar ya abre su regreso
    if sentido == "regreso" and not puede_regreso(db, usuario.id, viaje.pais, datos):
        raise ValueError("sin regreso")
    abierto = tramo_abierto(db, viaje)
    if abierto is not None:
        if abierto.ruta == ruta and sentido_de(abierto) == sentido:
            if abierto.auto_inicio:   # choosing the route already open CONFIRMS it: it is a chosen trip now (the km stay as they are)
                abierto.auto_inicio = False
                db.commit()
            return None
        if auto_cambiable(abierto, hoy):
            # started by the system: nothing was chosen, so its km are not kept on it; they all move to the route now chosen (capped, the
            # rest stays saved): the tramo closes with 0 km and the next one inherits everything walked since `desde`
            abierto.km_fijo = 0.0
            abierto.cerrado = True
        else:
            _cerrar(db, usuario, viaje, abierto)
    else:
        ult = _ultimo(db, viaje)
        if (ult is not None and ult.cerrado and viaje.ruta is None and not viaje.abandonado and ult.ruta == ruta
                and sentido_de(ult) == sentido and sobrante(db, usuario) >= datos["km"]):
            return None   # la acaba de terminar y lo que sobró alcanza para otra vuelta: repetirla solo gastaría esos km sin correr nada
    viaje.ruta = ruta
    _abrir(db, viaje, usuario.id, ruta, hoy, sentido)
    db.commit()
    revisar(db, usuario, hoy)   # leftovers can no longer complete the route they are applied to: no arrival at the moment of choosing
    return None


def _para_auto(rutas: list, ritmo: float, traido: float, corta: bool = False, ritmo_real: float = 0.0) -> str:
    """The route to auto-start among `rutas` (all pending): the recommended one among those at least twice as long as the km carried in (so the
    trip starts at 50 % or less and one walk never completes it); with none that long, the longest. With real pace data (`ritmo_real` > 0) the
    one the screen recommends after an arrival: the longest that pace finishes in `SEMANAS_META` weeks, or the shortest when none fits."""
    from .viaje import SEMANAS_META
    largas = [r for r in rutas if r["km"] >= 2 * traido]
    if largas:
        if ritmo_real > 0:
            return v.mas_larga_que_cabe(largas, ritmo_real, SEMANAS_META)
        return min(largas, key=lambda r: r["km"])["id"] if corta else v.recomendada(largas, ritmo, SEMANAS_META)
    return max(rutas, key=lambda r: r["km"])["id"]


def proxima_ruta(pais_id: str, rutas_en, hechas: set, ritmo: float, traido: float = 0.0, corta: bool = False,
                 ritmo_real: float = 0.0) -> tuple[str, str]:
    """(country, route id) the system starts for someone who did not choose: among the routes not done in the same country, those at least twice
    as long as the km that would be carried (`traido`) and, of those, the one the picker marks «Recomendada» (none that long: the longest
    pending one); with none pending, the next country's routes under the same rule (the last country repeats its recommendation).
    `corta` (group trips): the SHORTEST of those instead of the recommended one (a slow group never gets a route that takes months).
    `ritmo_real` > 0 (km a week really done lately): instead the LONGEST of those the pace finishes in `SEMANAS_META` weeks (the shortest when none
    fits), for `corta` or not: the route the screen recommends after an arrival.
    `rutas_en`: callable returning the routes of a country in the right version."""
    from .viaje import SEMANAS_META
    pendientes = [r for r in rutas_en(pais_id) if r["id"] not in hechas]
    if pendientes:
        return pais_id, _para_auto(pendientes, ritmo, traido, corta, ritmo_real)
    otra = siguiente_zona(pais_id, rutas_en, hechas)
    if otra is not None:
        return otra[0], _para_auto(otra[1], ritmo, traido, corta, ritmo_real)
    rutas = rutas_en(pais_id)
    if ritmo_real > 0:
        return pais_id, v.mas_larga_que_cabe(rutas, ritmo_real, SEMANAS_META)
    if corta:
        return pais_id, min(rutas, key=lambda r: r["km"])["id"]
    return pais_id, v.recomendada(rutas, ritmo, SEMANAS_META)


def siguiente_zona(pais_id: str, rutas_en, hechas: set) -> tuple[str, list] | None:
    """(zone, its routes not done yet) of the first OTHER zone with something pending: the ones after `pais_id` first, then the earlier ones
    (never back to level 1 of the zone just finished). None when nothing is pending anywhere else."""
    paises = list(datos_viaje.PAISES)
    antes = paises.index(pais_id) if pais_id in paises else len(paises)
    for otro in paises[antes + 1:] + paises[:antes]:
        pendientes = [r for r in rutas_en(otro) if r["id"] not in hechas]
        if pendientes:
            return otro, pendientes
    return None


def primera_pendiente(rutas: list) -> dict:
    """The route to point at in a zone: the lowest level, then the shortest."""
    return min(rutas, key=lambda r: (datos_viaje.nivel_de(r["id"]) or 0, r["km"]))


def auto_iniciar(db: Session, usuario: Usuario, hoy: date, viaje: Viaje | None = None, ult: ViajeTramo | None = None) -> bool:
    """Behaviour: after an arrival, if `AUTO_DIAS_PERSONAL` full days pass without choosing, starts the recommended next route (same version as
    the one just finished) with the capped leftovers of `elegir`, marked `auto_inicio`. Never for a trip that was never started or was abandoned
    on purpose. Idempotent (once the route is open nothing qualifies). True if it started one."""
    viaje = viaje or viaje_de(db, usuario)
    if viaje is None or viaje.ruta is not None or viaje.abandonado or viaje_etapas.es_orden(viaje):   # an ordered trip starts the next stage at once
        return False
    ult = ult or _ultimo(db, viaje)
    if ult is None or not ult.cerrado:
        return False
    sello = db.scalar(sa.select(Sello).where(Sello.usuario_id == usuario.id, Sello.pais == viaje.pais, Sello.clave == "p", Sello.ruta == ult.ruta))
    llego = (sello.ultima or sello.fecha) if sello is not None else None
    if llego is None or (hoy - llego).days <= AUTO_DIAS_PERSONAL:
        return False
    caminar = ult.ruta.endswith(datos_viaje.SUFIJO_CAMINATA)
    hechas = set(db.scalars(sa.select(Sello.ruta).where(Sello.usuario_id == usuario.id, Sello.pais == viaje.pais, Sello.clave == "p")))
    ritmo = v.ritmo_semanal(viaje_km.de_persona(db, usuario.id, hoy - timedelta(days=27)), hoy)
    abiertos = viaje_niveles.abiertos(db, uid=usuario.id)   # only a level the person has open can start by itself
    pais, ruta = proxima_ruta(viaje.pais, lambda p: viaje_niveles.solo_abiertas(datos_viaje.cargar(p)["rutas_caminata" if caminar else "rutas"], abiertos),
                              hechas, ritmo, sobrante(db, usuario), ritmo_real=ritmo)
    try:
        if pais != viaje.pais:
            cambiar_pais(db, usuario, pais, hoy)
        elegir(db, usuario, ruta, hoy)
    except ValueError:
        db.rollback()
        return False
    nuevo = _ultimo(db, viaje_de(db, usuario))
    if nuevo is not None and not nuevo.cerrado:
        nuevo.auto_inicio = True
        db.commit()
    return True


def abandonar(db: Session, usuario: Usuario, ruta: str, hoy: date) -> None:
    """Deja la ruta en curso y el viaje queda sin ruta: lo avanzado se guarda en su tramo, sin sello ni llegada. Antes se revisa la llegada
    (si ya había llegado, cuenta como llegada). Idempotente: solo actúa si `ruta` sigue siendo la ruta en curso."""
    revisar(db, usuario, hoy)
    viaje = viaje_de(db, usuario)
    if viaje is None or viaje.ruta is None or viaje.ruta != ruta or viaje_etapas.es_orden(viaje):   # ordered trips are left by choosing another stage
        return
    abierto = tramo_abierto(db, viaje)
    if abierto is not None:
        _cerrar(db, usuario, viaje, abierto)
    viaje.ruta = viaje.sentido = None
    viaje.abandonado = True
    db.commit()
    revisar(db, usuario, hoy)   # anota los lugares de lo que se cerró


def cambiar_pais(db: Session, usuario: Usuario, pais: str, hoy: date) -> None:
    """Pasa el viaje a otro país, solo cuando no hay ruta en curso (al llegar o al abandonar): los km y los sellos de lo anterior se quedan
    como están y, tras llegar, lo que sobró pasa a la ruta que se elija en el país nuevo. ValueError si no hay viaje, el país no existe o aún
    va en camino."""
    viaje = viaje_de(db, usuario)
    if viaje is None or pais not in datos_viaje.PAISES:
        raise ValueError("país desconocido")
    if viaje.pais == pais:
        return
    revisar(db, usuario, hoy)
    if viaje.ruta is not None:
        raise ValueError("va en camino")
    viaje.pais = pais
    db.commit()


def _sello(db: Session, usuario_id: int, pais: str, ruta: str, fecha: date, sentido: str) -> None:
    """Un sello por persona y ruta: la primera llegada lo crea y cada una de las siguientes le suma una ida o un regreso. Se llama una sola
    vez por llegada (`revisar`)."""
    viaje_lugares.sumar_sello(db, usuario_id, pais, ruta, "p", fecha, sentido)


def _reparar_cerrados(db: Session, usuario_id: int, viaje: Viaje, tramos: list[ViajeTramo]) -> None:
    """Heals closed tramos written while an arrival's activity was later corrected: their carried discount sat above what existed, so the
    km saved when they were closed came out too low (often 0). Only tramos whose stored discount exceeds the valid one are touched, and
    only upwards: the km are recomputed up to the day the next tramo was opened. Idempotent."""
    candidatos = [i for i, t in enumerate(tramos[:-1]) if t.cerrado and (t.descuento_km or 0.0) > 0.0 and t.km_fijo is not None]
    if not candidatos:
        return
    acts = viaje_km.de_persona(db, usuario_id, min(tramos[i].desde for i in candidatos))
    for i in candidatos:
        t = tramos[i]
        propias = v.sin_previo(acts, t.desde, t.previo_km)
        vigente = viaje_km.gastado_de(t, propias)
        ruta = viaje_largo.de_tramo(viaje.pais, t, False)
        if vigente >= t.descuento_km - 1e-9 or ruta is None:
            continue
        siguiente = tramos[i + 1]
        corte = siguiente.abierto or siguiente.creado.date()
        km = v.km_tramo([a for a in propias if a[0] <= corte], t.desde, vigente)
        antes = [x for x in tramos[:i] if x.cerrado and x.ruta == t.ruta and sentido_de(x) == sentido_de(t)]
        km = min(km, max(0.0, ruta["km"] - viaje_largo.previos(viaje.pais, antes, False) - 0.011))
        if km > t.km_fijo + 0.001:
            t.km_fijo = round(km, 3)



def revisar(db: Session, usuario: Usuario, hoy: date, fecha_minima: date | None = None) -> dict | None:
    """Si con sus actividades ya cruzó la meta: cierra el tramo con los km de la ruta, pone el sello (con la fecha de la actividad
    que cruzó) y deja el viaje sin ruta hasta que elija otra. Devuelve la llegada ({ruta, fecha, sobrante}) o None. Idempotente.
    También anota por qué lugares ha pasado (`viaje_lugares`). `fecha_minima`: la llegada no puede fecharse antes (al elegir una ruta con km
    que sobraban, llega al elegirla: el sello es de ese día, no del día de la actividad que ya estaba hecha)."""
    viaje = viaje_de(db, usuario)
    if viaje is None:
        return None
    if viaje_etapas.es_orden(viaje):
        return viaje_etapas.revisar(db, usuario, viaje, hoy, fecha_minima)
    tramos = _tramos(db, viaje)
    _reparar_cerrados(db, usuario.id, viaje, tramos)
    t = tramos[-1] if tramos and not tramos[-1].cerrado else None
    ruta = viaje_largo.de_tramo(viaje.pais, t, False) if t is not None else None
    llegada, km = None, 0.0
    if ruta is not None:
        previos = viaje_largo.previos(viaje.pais, [x for x in tramos if x.cerrado and x.ruta == ruta["id"] and sentido_de(x) == sentido_de(t)], False)
        acts = _acts(db, usuario.id, t)
        descuento = viaje_km.descuento_de(t, acts)
        ll = v.llegada(acts, ruta["km"] - previos, t.desde, descuento)
        if ll is not None and fecha_minima is not None and ll["fecha"] < fecha_minima:
            ll = {**ll, "fecha": fecha_minima}
        if ll is None:
            km = previos + v.km_tramo(acts, t.desde, descuento, t.km_fijo)
        else:
            # solo quien cierra el tramo cuenta la llegada: dos pedidos a la vez no la suman dos veces
            gano = db.execute(sa.update(ViajeTramo).where(ViajeTramo.id == t.id, ViajeTramo.cerrado.is_(False))
                              .values(km_fijo=round(ruta["km"] - previos, 3), cerrado=True)).rowcount
            if gano:
                viaje.ruta = viaje.sentido = None
                _sello(db, usuario.id, viaje.pais, ruta["id"], ll["fecha"], sentido_de(t))
                llegada = {"ruta": ruta["id"], "fecha": ll["fecha"], "sobrante": ll["sobrante"]}
            db.commit()
            if not gano:
                db.refresh(t)
                db.refresh(viaje)
    viaje_lugares.revisar(db, tramos, "p", ruta, km, commit=True)
    return llegada


def sobrante(db: Session, usuario: Usuario) -> float:
    """Lo que sobra tras llegar (pasará a la ruta que elija). 0 si el viaje sigue en camino o se abandonó la ruta."""
    viaje = viaje_de(db, usuario)
    t = _ultimo(db, viaje) if viaje is not None else None
    if t is None or not t.cerrado or viaje.ruta is not None or viaje.abandonado:
        return 0.0
    acts = _acts(db, usuario.id, t)
    return round(v.km_tramo(acts, t.desde, viaje_km.gastado_de(t, acts) + (t.km_fijo or 0.0)), 1)


def borrar_viaje(db: Session, uid: int) -> None:
    """Borra lo de «Tu viaje» de una persona: su viaje personal con sus tramos, sus sellos y sus fechas de paso. Sus tramos en viajes de
    grupo se quedan (sus km cuentan para el grupo) sin su nombre."""
    propio = sa.select(Viaje.id).where(Viaje.usuario_id == uid)
    db.execute(sa.delete(ViajeTramo).where(ViajeTramo.viaje_id.in_(propio)))
    db.execute(sa.update(ViajeTramo).where(ViajeTramo.usuario_id == uid).values(usuario_id=None))
    db.execute(sa.delete(Viaje).where(Viaje.usuario_id == uid))
    db.execute(sa.delete(Sello).where(Sello.usuario_id == uid))
    db.execute(sa.delete(PasoLugar).where(PasoLugar.usuario_id == uid))


def lugares_de(salida: dict, ruta: dict, zona: str | None = None, km: float = 0.0, idioma: str = "es", sentido: str = "ida") -> list[dict]:
    """Los lugares que pinta la tarjeta de Hoy, en el orden en que se recorren (la salida en el km 0). Con `zona`, cada uno trae además
    `dato` y `nota` (lo que dice su globito al tocarlo, ya escrito; solo si hay), sin consultas: salen del catálogo con los `km` avanzados."""
    out = []
    for x in ({**salida, "km": 0}, *ruta["paradas"]):
        extra = vestuario_motor.lugar_info(zona, x["id"], x["km"], km, idioma, sentido) if zona else {}
        out.append({"nombre": x["nombre"], "km": x["km"], "dibujo": x["dibujo"], **extra})
    return out


def camino_de(ruta: dict, km: float) -> dict:
    """Lo que la tarjeta de Hoy dice de una ruta en curso ya vista en su sentido, con `km` avanzados: {km, pct, falta: {lugar, km, dibujo}}
    (`dibujo` = el id del dibujo del siguiente lugar, el de `site/viaje_dibujos.js`; vacío si no tiene)."""
    # en camino nunca se redondea hasta la meta (35 de 35 sin haber llegado)
    visto = min(round(km, 1), round(ruta["km"] - 0.1, 1))
    sigue = next(x for x in ruta["paradas"] if x["km"] > visto)
    return {"km": visto, "pct": round(min(km, ruta["km"]) / ruta["km"] * 100, 1),
            "falta": {"lugar": sigue["nombre"], "km": round(sigue["km"] - visto, 1), "dibujo": sigue.get("dibujo") or ""}}


def _viste(db: Session, usuario: Usuario, zona: str) -> dict:
    """`{"viste": [...], "mascota": id}` con lo que lleva la persona en la zona de su viaje y la mascota que eligió (una consulta cada uno); lo que no hay no sale."""
    viste = vestuario.de_persona(db, usuario.id, zona)
    pet = premios.mascotas_de(db, [usuario.id], zona).get(usuario.id)
    return {**({"viste": viste} if viste else {}), **({"mascota": pet} if pet else {})}


DIAS_NUEVO = 1   # `paso.nuevo`: the viewer crossed that place within this many days


def marcar_nuevos(db: Session, usuario_id: int, hoy: date, pendientes: list) -> None:
    """Sets `nuevo: True` on every `paso` in `pendientes` ([(paso, zona, place id)]) whose place the person crossed in the last `DIAS_NUEVO`
    days (any route or origin). One query for all the cards of a request; the place id never reaches the output."""
    if not pendientes:
        return
    # the FIRST time the person ever crossed the place (any route or origin): the garment is hers once, so a later crossing of the same
    # place in another trip, or again after a correction, is never new. One query: crossed in the window and never before it.
    desde = hoy - timedelta(days=DIAS_NUEVO)
    antes = sa.orm.aliased(PasoLugar)
    cruzados = set(db.execute(sa.select(PasoLugar.pais, PasoLugar.lugar).where(
        PasoLugar.usuario_id == usuario_id, PasoLugar.fecha >= desde,
        ~sa.exists().where(antes.usuario_id == PasoLugar.usuario_id, antes.pais == PasoLugar.pais, antes.lugar == PasoLugar.lugar,
                           antes.fecha < desde))).all())
    for paso, zona, lugar in pendientes:
        if (zona, lugar) in cruzados:
            paso["nuevo"] = True


def la_mas_nueva(items: list[dict]) -> list[dict]:
    """The one thing that is celebrated by itself: the first of `items` (already ordered by importance), as a list of at most one. Pure."""
    return items[:1]


def resumir_novedades(items: list[dict], idioma: str, maximo: int = 5) -> list[dict]:
    """More than `maximo` things won while away become ONE summary item (so the carousel stays short): {cosa «resumen_nuevas», nombre «Ganaste 7
    cosas mientras no estabas», dato, zona, lista: [«<name> · el 15 de enero»], cosas: [the ids]}. Pure; up to `maximo` items pass untouched."""
    if len(items) <= maximo:
        return items
    lista = [" · ".join(x for x in (str(i.get("titulo") or i.get("nombre") or ""), i.get("cuando")) if x) for i in items]
    if len(lista) > LISTA_RESUMEN + 1:
        # A fixed-size card: the first lines and how many more (everything stays in Mi monito).
        lista = lista[:LISTA_RESUMEN] + [i18n.t("viaje.novedades_mas", idioma, n=len(items) - LISTA_RESUMEN)]
    return [{"cosa": "resumen_nuevas", "nombre": i18n.t("viaje.novedades_resumen", idioma, n=len(items)), "dato": "", "zona": items[0].get("zona", ""),
             "lista": lista, "cosas": [i["cosa"] for i in items]}]


def cosas_nuevas(db: Session, usuario_id: int, hoy: date, idioma: str, dias: int = 1, callados: set | frozenset = frozenset()) -> list[dict]:
    """Every garment the person won by crossing a place for the FIRST time in the last `dias` days, newest first, for the «while you were away»
    celebration: [{cosa, nombre, dato, zona}]. One query; place ids and dates never reach the output. `callados`: {(zone, place id)} not celebrated."""
    desde = hoy - timedelta(days=dias)
    antes = sa.orm.aliased(PasoLugar)
    filas = db.execute(sa.select(PasoLugar.pais, PasoLugar.lugar, sa.func.min(PasoLugar.fecha)).where(
        PasoLugar.usuario_id == usuario_id, PasoLugar.fecha >= desde,
        ~sa.exists().where(antes.usuario_id == PasoLugar.usuario_id, antes.pais == PasoLugar.pais, antes.lugar == PasoLugar.lugar,
                           antes.fecha < desde)).group_by(PasoLugar.pais, PasoLugar.lugar).order_by(sa.func.min(PasoLugar.fecha).desc())).all()
    salida, vistas = [], set()
    for pais, lugar, fecha in filas:
        if (pais, lugar) in callados:
            continue
        try:
            x = vestuario_motor.vestuario(pais)["lugares"].get(lugar)
        except Exception:   # noqa: BLE001 - an unknown zone just has no garment
            x = None
        if not x or x["cosa"] in vistas:
            continue
        vistas.add(x["cosa"])
        cuando = premios.cuando_de(date.fromisoformat(str(fecha)[:10]), hoy, idioma)   # the day it was earned, not «today»
        salida.append({"cosa": x["cosa"], "nombre": i18n.t(f"viaje.cosa.{x['cosa']}", idioma), "dato": x["dato_en"] if idioma == "en" else x["dato"], "zona": pais,
                       **({"cuando": cuando} if cuando else {})})
    return salida


def vista_hoy(pais: dict, ruta: dict, sentido: str, zona: str, km: float | None, idioma: str = "es", pendientes: list | None = None) -> dict:
    """Lo común de las tarjetas de Hoy (personal y de grupo): la ruta vista en su sentido (en el regreso `ruta` es el lugar al que se regresa y
    `lugares` van del destino al inicio) y su avance. `km` None = llegada (km = total, sin pct, falta ni paso); con km, `camino_de` y el globito
    `paso` si hay. -> {ruta_id, ruta, sentido, total, lugares, zona, km, [pct, falta, paso], [version: «<ruta> · versión caminata», solo en caminata]}"""
    salida, vista = pais["inicio"], ruta
    if sentido == "regreso":
        salida, vista = v.al_reves(salida, ruta)
    avance = {"km": ruta["km"]} if km is None else camino_de(vista, km)
    paso = None if km is None else vestuario_motor.paso(zona, vista, km, idioma, sentido)   # el globito de «cosa nueva» (sin él, la clave no sale)
    if paso:
        avance["paso"] = paso
        if pendientes is not None:   # the caller marks `nuevo` later with one query for all cards
            pendientes.append((paso, zona, vestuario_motor.paso_id(zona, vista, km, sentido)))
    # a walking route shows its own km (`total`, `km`) and, only then, the discreet line «<ruta> · versión caminata» (`version`)
    version = {"version": i18n.t("viaje.version_caminata", idioma, ruta=vista["nombre"])} if ruta.get("caminata") else {}
    return {"ruta_id": ruta["id"], "ruta": vista["nombre"], "sentido": sentido, "total": ruta["km"],
            "lugares": lugares_de(salida, vista, zona, avance["km"], idioma, sentido), "zona": zona, **avance, **version}


def _tarjeta(db: Session, usuario: Usuario, pais: dict, ruta: dict, sentido: str, zona: str, km: float | None, idioma: str = "es", pendientes: list | None = None) -> dict:
    """Lo que pinta la tarjeta de Hoy del viaje personal: `vista_hoy` más la foto propia (la cara del corredor; None sin foto), el reloj y lo que lleva puesto."""
    return {**vista_hoy(pais, ruta, sentido, zona, km, idioma, pendientes), "foto": perfil.urls_foto(db, [usuario.id]).get(usuario.id),
            "reloj": usuario.id in tubo.con_reloj(db, [usuario.id]), **_viste(db, usuario, zona)}


def trae_de(tramos: list, hoy: date, dias: int = 0) -> dict | None:
    """What the card says the day a route was chosen: {km: leftover km applied to it, guardados: leftover km kept for the next route}.
    Only tramos opened within the last `dias` days count; None when nothing was carried or kept."""
    nuevos = [t for t in tramos if not t.cerrado and t.abierto is not None and t.abierto >= hoy - timedelta(days=dias) and ((t.traido_km or 0.0) > 0 or (t.retenido_km or 0.0) > 0)]
    if not nuevos:
        return None
    return {"km": round(sum(t.traido_km or 0.0 for t in nuevos), 1), "guardados": round(sum(t.retenido_km or 0.0 for t in nuevos), 1)}


def _km_antes(actividades: list, t: ViajeTramo, km: float, descuento: float) -> float | None:
    """Los km de la tarjeta antes de lo último que se sumó (el día más reciente con km nuevos): para repetir la carrera del monito en Hoy y en
    el mapa grande. Solo un número (sin fechas). None si no hay nada que repetir."""
    por_dia: dict = {}
    for f, k in v.eventos_netos(actividades, t.desde, descuento):
        por_dia[f] = por_dia.get(f, 0.0) + k
    if not por_dia or km <= 0.0:
        return None
    ultimo = por_dia[max(por_dia)]
    return round(max(0.0, km - ultimo), 3) if ultimo > 0.0 else None


def para_hoy(db: Session, usuario: Usuario, hoy: date, saltados: set, con_actividad: bool, idioma: str = "es", pendientes: list | None = None) -> dict | None:
    """Lo que Hoy sabe de Tu viaje (`ui.viaje`), barato: 1 consulta sin viaje; con viaje en camino, 7 (viaje, tramos, los km de Garmin y
    a mano, la foto, el reloj y lo que lleva puesto; ya terminado, 5) mientras no haya un lugar nuevo que anotar.
    En el regreso, `ruta` es el lugar al que se regresa y `lugares` van del destino al inicio.
    Lista blanca exacta y sin fechas: invitar {estado, ocultar} | en_camino {estado, pct, falta: {lugar, km}, y lo de `_tarjeta`, paso? {cosa, nombre, dato}, zona, viste?, desde_hoy? (True en la primera tarjeta de un viaje nuevo: sin km, empezó hoy), km_antes? (los km antes de lo último que se sumó)} |
    llego {estado, y lo de `_tarjeta` con km = total, zona, viste?}.
    Tras abandonar la ruta (viaje sin ruta) no hay nada que mostrar: None.
    `invitar` solo con actividades y si no dijo «Ahora no» (`saltados` = sus `avisos_ocultos` ya leídos). Si algo truena, None y se
    registra: Hoy nunca se cae por el viaje. Solo llega a la llegada con `revisar` (idempotente).
    `paso.nuevo` (True si cruzó ese lugar en los últimos 7 días): con `pendientes` (lista compartida) lo marca quien la llama con `marcar_nuevos`; sin ella, aquí."""
    propios = pendientes is None
    pendientes = [] if propios else pendientes
    try:
        viaje = viaje_de(db, usuario)
        if viaje is None:
            return {"estado": "invitar", "ocultar": "/api/viaje/ocultar"} if con_actividad and AVISO_HOY not in saltados else None
        if viaje_etapas.es_orden(viaje):   # the card of the piece the ordered trip is in (only with the switch on)
            tarjeta = viaje_etapas.tarjeta_hoy(db, usuario, viaje, hoy, idioma)
            return None if tarjeta is None else {**tarjeta, "foto": perfil.urls_foto(db, [usuario.id]).get(usuario.id),
                                                 "reloj": usuario.id in tubo.con_reloj(db, [usuario.id]),
                                                 **(_viste(db, usuario, viaje.pais) if viaje.pais in datos_viaje.PAISES else {})}   # no wardrobe yet (B4)
        tramos = _tramos(db, viaje)
        if not tramos:
            return None
        ult = tramos[-1]
        if ult.cerrado and viaje.ruta is None and not viaje.abandonado and auto_iniciar(db, usuario, hoy, viaje, ult):
            return para_hoy(db, usuario, hoy, saltados, con_actividad, idioma, pendientes)   # the route started by itself: the card of the new one
        if viaje.ruta is None and viaje.abandonado:
            viaje_lugares.revisar(db, tramos, "p", None, 0.0, commit=True)
            return None
        ruta = viaje_largo.de_tramo(viaje.pais, ult, False, idioma)
        if ruta is None:
            return None
        sentido = sentido_de(ult)
        pais = datos_viaje.cargar(viaje.pais, idioma)
        if ult.cerrado:
            viaje_lugares.revisar(db, tramos, "p", None, 0.0, commit=True)   # un viaje ya terminado: se anota una vez
            return {"estado": "llego", **_tarjeta(db, usuario, pais, ruta, sentido, viaje.pais, None, idioma)}
        previos = viaje_largo.previos(viaje.pais, [t for t in tramos if t.cerrado and t.ruta == ruta["id"] and sentido_de(t) == sentido], False)
        actividades = _acts(db, usuario.id, ult)
        descuento = viaje_km.descuento_de(ult, actividades)
        km_tramo = v.km_tramo(actividades, ult.desde, descuento, ult.km_fijo)
        km = previos + km_tramo
        if km >= ruta["km"] - 0.01 and revisar(db, usuario, hoy) is not None:
            return {"estado": "llego", **_tarjeta(db, usuario, pais, ruta, sentido, viaje.pais, None, idioma)}
        viaje_lugares.revisar(db, tramos, "p", ruta, km, commit=True)
        antes = _km_antes(actividades, ult, km, descuento)
        tarjeta = _tarjeta(db, usuario, pais, ruta, sentido, viaje.pais, km, idioma, pendientes)
        if len(tramos) > 1 and tarjeta.get("falta"):   # the next stop is the place the person just reached: say «pass again», not «you need 15 km for it»
            previa = viaje_largo.de_tramo(viaje.pais, tramos[-2], False, idioma)
            if previa is not None and previa["nombre"] == tarjeta["falta"]["lugar"] and tramos[-2].cerrado and (tramos[-2].km_fijo or 0.0) >= previa["km"] - 0.05:
                tarjeta["falta"]["repite"] = True
        if propios:
            marcar_nuevos(db, usuario.id, hoy, pendientes)
        if (premio := premios.globito(db, usuario.id, hoy, idioma)) is not None:   # dances B7: a new prize takes the place of the «new thing» globito
            tarjeta["paso"] = premio
        desde_hoy = ult.desde == hoy and km_tramo <= 0.0   # the first card of a new trip: nothing earlier counts
        trae = trae_de([ult], hoy)
        auto = bool(ult.auto_inicio) and ult.abierto is not None and (hoy - ult.abierto).days <= AUTO_AVISO_DIAS
        return {"estado": "en_camino", **tarjeta, **({"auto": True} if auto else {}), **({"cambio": True} if auto_cambiable(ult, hoy) else {}), **({} if antes is None else {"km_antes": antes}), **({"desde_hoy": True} if desde_hoy else {}),
                **({"trae": trae} if trae else {})}
    except Exception:   # noqa: BLE001 - Hoy no depende del viaje
        log.exception("ui.viaje de usuario %s", usuario.id)
        db.rollback()
        return None
