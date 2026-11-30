"""Tu viaje personal: empezar, cambiar de ruta y detectar la llegada (lógica; las rutas HTTP son de V2).
La llegada se detecta al abrir (`revisar`): es idempotente, pues sale de las actividades y de filas con restricción única."""
import logging
from datetime import date

import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import viaje as datos_viaje
from dashboard import viaje as v

from . import viaje_km, viaje_lugares
from .modelos import PasoLugar, Sello, Viaje, ViajeTramo, Usuario

log = logging.getLogger(__name__)
AVISO_HOY = "viaje_hoy"   # `avisos_ocultos`: dijo «Ahora no» a la invitación de Hoy


def viaje_de(db: Session, usuario: Usuario) -> Viaje | None:
    return db.scalar(sa.select(Viaje).where(Viaje.usuario_id == usuario.id))


def _ultimo(db: Session, viaje: Viaje) -> ViajeTramo | None:
    return db.scalar(sa.select(ViajeTramo).where(ViajeTramo.viaje_id == viaje.id).order_by(ViajeTramo.id.desc()))


def tramo_abierto(db: Session, viaje: Viaje) -> ViajeTramo | None:
    t = _ultimo(db, viaje)
    return t if t is not None and not t.cerrado else None


def _tramos(db: Session, viaje: Viaje) -> list[ViajeTramo]:
    return list(db.scalars(sa.select(ViajeTramo).where(ViajeTramo.viaje_id == viaje.id).order_by(ViajeTramo.id)))


def rutas_inscritas(db: Session, viaje: Viaje | None) -> set:
    """Las rutas a las que esta persona se ha inscrito (tiene un tramo; no se borran al cambiar de ruta ni al repetirla)."""
    if viaje is None:
        return set()
    return set(db.scalars(sa.select(ViajeTramo.ruta).where(ViajeTramo.viaje_id == viaje.id).distinct()))


def _abrir(db: Session, viaje: Viaje, usuario_id: int, ruta: str, hoy: date) -> ViajeTramo:
    """Tramo nuevo. Si hubo uno antes, sigue su `desde` y su descuento más lo ya gastado: así pasa lo que sobra a la ruta siguiente
    y no se pierde una corrida que Garmin mandó tarde."""
    ant = _ultimo(db, viaje)
    desde, descuento = (hoy, 0.0) if ant is None else (ant.desde, (ant.descuento_km or 0.0) + (ant.km_fijo or 0.0))
    t = ViajeTramo(viaje_id=viaje.id, ruta=ruta, usuario_id=viaje.usuario_id or usuario_id, desde=desde, descuento_km=descuento)
    db.add(t)
    db.flush()
    return t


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


def _previos(db: Session, viaje: Viaje, ruta: dict) -> float:
    """Km que esta persona ya llevaba en esta ruta en tramos cerrados (al cambiar de ruta y volver, continúa ahí)."""
    fijos = db.scalars(sa.select(ViajeTramo.km_fijo).where(
        ViajeTramo.viaje_id == viaje.id, ViajeTramo.ruta == ruta["id"], ViajeTramo.cerrado.is_(True)).order_by(ViajeTramo.id)).all()
    return v.previos(list(fijos), ruta["km"])


def _km_del_tramo(db: Session, usuario: Usuario, t: ViajeTramo) -> float:
    """Solo los km del tramo (sin los previos de la ruta)."""
    return v.km_tramo(viaje_km.de_persona(db, usuario.id, t.desde), t.desde, t.descuento_km, t.km_fijo)


def km_actual(db: Session, usuario: Usuario, viaje: Viaje) -> float:
    """Km en la ruta en curso: lo de tramos anteriores de esa misma ruta más lo del tramo abierto."""
    t = tramo_abierto(db, viaje)
    if t is None:
        return 0.0
    ruta = datos_viaje.ruta_de(viaje.pais, t.ruta)
    previos = _previos(db, viaje, ruta) if ruta else 0.0
    return previos + _km_del_tramo(db, usuario, t)


def km_por_ruta(db: Session, usuario: Usuario, viaje: Viaje, rutas: list) -> dict:
    """Avance guardado en cada ruta ({id: km}): lo de sus tramos cerrados y, en la ruta en curso, también el tramo abierto."""
    abierto = tramo_abierto(db, viaje)
    out = {}
    for r in rutas:
        out[r["id"]] = _previos(db, viaje, r) + (_km_del_tramo(db, usuario, abierto) if abierto is not None and abierto.ruta == r["id"] else 0.0)
    return out


def ultima_ruta(db: Session, viaje: Viaje) -> str | None:
    """La ruta del último tramo (la que acaba de terminarse cuando el viaje no tiene ruta en curso)."""
    t = _ultimo(db, viaje)
    return t.ruta if t is not None else None


def elegir(db: Session, usuario: Usuario, ruta: str, hoy: date) -> None:
    """Cambia de ruta (o elige la siguiente tras llegar). El avance de la anterior se guarda en su tramo. ValueError si no existe."""
    viaje = viaje_de(db, usuario)
    if viaje is None or datos_viaje.ruta_de(viaje.pais, ruta) is None:
        raise ValueError("ruta desconocida")
    revisar(db, usuario, hoy)
    abierto = tramo_abierto(db, viaje)
    if abierto is not None:
        if abierto.ruta == ruta:
            return
        abierto.km_fijo = round(_km_del_tramo(db, usuario, abierto), 3)
        abierto.cerrado = True
    viaje.ruta = ruta
    _abrir(db, viaje, usuario.id, ruta, hoy)
    db.commit()
    revisar(db, usuario, hoy)


def cambiar_pais(db: Session, usuario: Usuario, pais: str, hoy: date) -> None:
    """Pasa el viaje a otro país, solo cuando no hay ruta en curso (al llegar): los km y los sellos de lo anterior se quedan como están y lo que
    sobró pasa a la ruta que se elija en el país nuevo. ValueError si no hay viaje, el país no existe o aún va en camino."""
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


def _sello(db: Session, usuario_id: int, pais: str, ruta: str, fecha: date) -> None:
    """Un sello por persona y ruta; si ya existe (otra pestaña, otro cálculo) no hace nada."""
    if db.scalar(sa.select(Sello.id).where(Sello.usuario_id == usuario_id, Sello.ruta == ruta, Sello.clave == "p")) is not None:
        return
    try:
        with db.begin_nested():
            db.add(Sello(usuario_id=usuario_id, pais=pais, ruta=ruta, clave="p", fecha=fecha))
    except IntegrityError:
        pass


def revisar(db: Session, usuario: Usuario, hoy: date) -> dict | None:
    """Si con sus actividades ya cruzó la meta: cierra el tramo con los km de la ruta, pone el sello (con la fecha de la actividad
    que cruzó) y deja el viaje sin ruta hasta que elija otra. Devuelve la llegada ({ruta, fecha, sobrante}) o None. Idempotente.
    También anota por qué lugares ha pasado (`viaje_lugares`)."""
    viaje = viaje_de(db, usuario)
    if viaje is None:
        return None
    tramos = _tramos(db, viaje)
    t = tramos[-1] if tramos and not tramos[-1].cerrado else None
    ruta = datos_viaje.ruta_de(viaje.pais, t.ruta) if t is not None else None
    llegada, km = None, 0.0
    if ruta is not None:
        previos = v.previos([x.km_fijo for x in tramos if x.cerrado and x.ruta == ruta["id"]], ruta["km"])
        acts = viaje_km.de_persona(db, usuario.id, t.desde)
        ll = v.llegada(acts, ruta["km"] - previos, t.desde, t.descuento_km)
        if ll is None:
            km = previos + v.km_tramo(acts, t.desde, t.descuento_km, t.km_fijo)
        else:
            t.km_fijo = round(ruta["km"] - previos, 3)
            t.cerrado = True
            viaje.ruta = None
            _sello(db, usuario.id, viaje.pais, ruta["id"], ll["fecha"])
            db.commit()
            llegada = {"ruta": ruta["id"], "fecha": ll["fecha"], "sobrante": ll["sobrante"]}
    viaje_lugares.revisar(db, tramos, "p", ruta, km, commit=True)
    return llegada


def sobrante(db: Session, usuario: Usuario) -> float:
    """Lo que sobra tras llegar (pasará a la ruta que elija). 0 si el viaje sigue en camino."""
    viaje = viaje_de(db, usuario)
    t = _ultimo(db, viaje) if viaje is not None else None
    if t is None or not t.cerrado or viaje.ruta is not None:
        return 0.0
    acts = viaje_km.de_persona(db, usuario.id, t.desde)
    return round(v.km_tramo(acts, t.desde, (t.descuento_km or 0.0) + (t.km_fijo or 0.0)), 1)


def borrar_viaje(db: Session, uid: int) -> None:
    """Borra lo de «Tu viaje» de una persona: su viaje personal con sus tramos, sus sellos y sus fechas de paso. Sus tramos en viajes de
    grupo se quedan (sus km cuentan para el grupo) sin su nombre."""
    propio = sa.select(Viaje.id).where(Viaje.usuario_id == uid)
    db.execute(sa.delete(ViajeTramo).where(ViajeTramo.viaje_id.in_(propio)))
    db.execute(sa.update(ViajeTramo).where(ViajeTramo.usuario_id == uid).values(usuario_id=None))
    db.execute(sa.delete(Viaje).where(Viaje.usuario_id == uid))
    db.execute(sa.delete(Sello).where(Sello.usuario_id == uid))
    db.execute(sa.delete(PasoLugar).where(PasoLugar.usuario_id == uid))


def para_hoy(db: Session, usuario: Usuario, hoy: date, saltados: set, con_actividad: bool, idioma: str = "es") -> dict | None:
    """Lo que Hoy sabe de Tu viaje (`ui.viaje`), barato: 1 consulta sin viaje; con viaje, 4 (viaje, tramos y los km de Garmin y a mano)
    mientras no haya un lugar nuevo que anotar.
    Lista blanca exacta y sin fechas: invitar {estado, ocultar} | en_camino {estado, ruta, km, total, pct} | llego {estado, ruta}.
    `invitar` solo con actividades y si no dijo «Ahora no» (`saltados` = sus `avisos_ocultos` ya leídos). Si algo truena, None y se
    registra: Hoy nunca se cae por el viaje. Solo llega a la llegada con `revisar` (idempotente)."""
    try:
        viaje = viaje_de(db, usuario)
        if viaje is None:
            return {"estado": "invitar", "ocultar": "/api/viaje/ocultar"} if con_actividad and AVISO_HOY not in saltados else None
        tramos = _tramos(db, viaje)
        if not tramos:
            return None
        ult = tramos[-1]
        ruta = datos_viaje.ruta_de(viaje.pais, ult.ruta, idioma=idioma)
        if ruta is None:
            return None
        if ult.cerrado:
            viaje_lugares.revisar(db, tramos, "p", None, 0.0, commit=True)   # un viaje ya terminado: se anota una vez
            return {"estado": "llego", "ruta": ruta["nombre"]}
        previos = v.previos([t.km_fijo for t in tramos if t.cerrado and t.ruta == ruta["id"]], ruta["km"])
        km = previos + v.km_tramo(viaje_km.de_persona(db, usuario.id, ult.desde), ult.desde, ult.descuento_km, ult.km_fijo)
        if km >= ruta["km"] - 0.01 and revisar(db, usuario, hoy) is not None:
            return {"estado": "llego", "ruta": ruta["nombre"]}
        viaje_lugares.revisar(db, tramos, "p", ruta, km, commit=True)
        km = min(km, ruta["km"])
        return {"estado": "en_camino", "ruta": ruta["nombre"], "km": round(km, 1), "total": ruta["km"],
                "pct": round(km / ruta["km"] * 100, 1)}
    except Exception:   # noqa: BLE001 - Hoy no depende del viaje
        log.exception("ui.viaje de usuario %s", usuario.id)
        db.rollback()
        return None
