"""Vestuario del monito en la web (docs/PLAN_VESTUARIO.md): lo que lleva puesto cada persona en una zona. Lógica, sin rutas.
Todo sale de `pasos_lugar` (por dónde pasó y cuándo, venga de un viaje personal o de uno de grupo): no hay tabla propia de lo que se ganó.
Solo sale lo que lleva puesto (ids de cosa): nunca ids de lugar ni fechas, y menos de otra persona. Lo que cada persona eligió
llevar (`vestuario_puesto`, V5) se lee con UNA consulta más para todas (y solo si alguien ganó algo); sin elección, la cosa más nueva de cada ranura."""
import sqlalchemy as sa
from sqlalchemy.orm import Session

from dashboard import premios as motor_premios
from dashboard import vestuario as v
from viaje import orden
from viaje import vestuario as catalogo

from .modelos import PasoLugar, Premio, VestuarioPuesto


def elecciones_de(db: Session, uids, zonas) -> dict:
    """Lo que eligieron llevar: {(uid, zona): {ranura: {"cosa": id|None, "ultima": id|None}}}. UNA consulta para todas las personas y zonas."""
    out: dict = {}
    for uid, zona, ranura, cosa, ultima in db.execute(sa.select(VestuarioPuesto.usuario_id, VestuarioPuesto.zona, VestuarioPuesto.ranura,
            VestuarioPuesto.cosa, VestuarioPuesto.ultima).where(VestuarioPuesto.usuario_id.in_(uids), VestuarioPuesto.zona.in_(zonas))):
        out.setdefault((uid, zona), {})[ranura] = {"cosa": cosa, "ultima": ultima}
    return out


def _puestos(db: Session, uids, zonas, elecciones: dict | None = None) -> dict:
    """{(uid, zona): ([ids de cosa], ¿tiene todas las de la zona?)} de lo que lleva cada persona en cada zona; una consulta de lo ganado y otra de
    lo elegido (solo si hay algo ganado). Solo las que llevan algo. `elecciones` {(uid, zona): {ranura: {cosa, ultima}}} reemplaza la lectura."""
    de_lugares = [z for z in zonas if z not in orden.TRIPS]
    filas = db.execute(sa.select(PasoLugar.usuario_id, PasoLugar.pais, PasoLugar.lugar, sa.func.min(PasoLugar.fecha)).where(
        PasoLugar.usuario_id.in_(uids), PasoLugar.pais.in_(de_lugares)).group_by(PasoLugar.usuario_id, PasoLugar.pais, PasoLugar.lugar)).all() if de_lugares else []
    por: dict[tuple, list] = {}
    for uid, zona, lugar, fecha in filas:
        por.setdefault((uid, zona), []).append((lugar, fecha))
    de_numero = [z for z in zonas if z in orden.TRIPS]
    if de_numero:   # an ordered trip: the clothes are the clothing prizes won by number of stamps (never deleted), dated the day they were won
        for uid, zona, clave, fecha in db.execute(sa.select(Premio.usuario_id, Premio.zona, Premio.clave, Premio.fecha).where(
                Premio.usuario_id.in_(uids), Premio.zona.in_(de_numero), Premio.clave.in_(motor_premios.ROPA))):
            por.setdefault((uid, zona), []).append((clave, fecha))
    if not por:
        return {}
    if elecciones is None:
        elecciones = elecciones_de(db, uids, zonas)
    salida = {}
    for (uid, zona), lugares in por.items():
        ganadas = v.coleccion(zona, lugares)
        puesto = v.puesto(ganadas, elecciones.get((uid, zona)))
        if puesto:
            salida[(uid, zona)] = (puesto, len(ganadas) == len(catalogo(zona)["cosas"]))
    return salida


def de_varias(db: Session, uids, zona: str | None) -> dict[int, list[str]]:
    """Lo que lleva puesto cada persona de `uids` en la zona `zona` (el país de la ruta que se mira): {uid: [ids de cosa]}, sin las personas que no
    llevan nada. Dos consultas para todas (lo ganado y lo elegido), nunca una por persona. Sin zona, o sin personas, no consulta."""
    uids = sorted(set(uids))
    if zona is None or not uids:
        return {}
    return {uid: p for (uid, _), (p, _c) in _puestos(db, uids, [zona]).items()}


def de_persona(db: Session, uid: int, zona: str | None) -> list[str]:
    """Lo que lleva puesto una persona en `zona`: [ids de cosa] (vacío si nada). Dos consultas."""
    return de_varias(db, [uid], zona).get(uid, [])


def de_zonas(db: Session, uid: int, zonas) -> dict[str, list[str]]:
    """Lo que lleva una persona en cada una de `zonas` (el pasaporte): {zona: [ids de cosa]}, solo las zonas donde lleva algo. Dos consultas."""
    return {z: p for (_, z), (p, _c) in _puestos(db, [uid], list(zonas)).items()}


def de_zonas_completo(db: Session, uid: int, zonas) -> tuple[dict[str, list[str]], set[str]]:
    """Como `de_zonas` y, además, las zonas donde la persona ya tiene TODAS las cosas («Vestuario completo»). Dos consultas."""
    por = _puestos(db, [uid], list(zonas))
    return {z: p for (_, z), (p, _c) in por.items()}, {z for (_, z), (_p, c) in por.items() if c}


def coleccion_de(db: Session, uid: int, zona: str) -> list:
    """What the person won in `zona`, oldest first (`dashboard.vestuario.coleccion`): by place passed, or, in an ordered trip, by the clothing prizes
    won by number of stamps. One query."""
    if zona in orden.TRIPS:
        filas = db.execute(sa.select(Premio.clave, Premio.fecha).where(Premio.usuario_id == uid, Premio.zona == zona,
                                                                         Premio.clave.in_(motor_premios.ROPA))).all()
        return v.coleccion_por_numero(zona, [tuple(x) for x in filas])
    filas = db.execute(sa.select(PasoLugar.lugar, sa.func.min(PasoLugar.fecha)).where(PasoLugar.usuario_id == uid, PasoLugar.pais == zona).group_by(PasoLugar.lugar)).all()
    return v.coleccion(zona, [tuple(x) for x in filas])
