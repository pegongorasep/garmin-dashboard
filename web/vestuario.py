"""Vestuario del monito en la web (docs/PLAN_VESTUARIO.md): lo que lleva puesto cada persona en una zona. Lógica, sin rutas.
Todo sale de `pasos_lugar` (por dónde pasó y cuándo, venga de un viaje personal o de uno de grupo): no hay tabla propia de lo que se ganó.
Solo sale lo que lleva puesto (ids de cosa): nunca ids de lugar ni fechas, y menos de otra persona. `elecciones` ({ranura: cosa|None}, una por
persona) es lo que llegará con «elegir qué llevas puesto» (V5); sin ellas, la cosa más nueva de cada ranura."""
import sqlalchemy as sa
from sqlalchemy.orm import Session

from dashboard import vestuario as v

from .modelos import PasoLugar


def _puestos(db: Session, uids, zonas, elecciones: dict | None) -> dict:
    """{(uid, zona): [ids de cosa]} de lo que lleva cada persona en cada zona; una sola consulta. Solo las que llevan algo. `elecciones`: {uid: {ranura: cosa|None}}."""
    filas = db.execute(sa.select(PasoLugar.usuario_id, PasoLugar.pais, PasoLugar.lugar, sa.func.min(PasoLugar.fecha)).where(
        PasoLugar.usuario_id.in_(uids), PasoLugar.pais.in_(zonas)).group_by(PasoLugar.usuario_id, PasoLugar.pais, PasoLugar.lugar)).all()
    por: dict[tuple, list] = {}
    for uid, zona, lugar, fecha in filas:
        por.setdefault((uid, zona), []).append((lugar, fecha))
    salida = {}
    for (uid, zona), lugares in por.items():
        puesto = v.puesto(v.coleccion(zona, lugares), (elecciones or {}).get(uid))
        if puesto:
            salida[(uid, zona)] = puesto
    return salida


def de_varias(db: Session, uids, zona: str | None, elecciones: dict | None = None) -> dict[int, list[str]]:
    """Lo que lleva puesto cada persona de `uids` en la zona `zona` (el país de la ruta que se mira): {uid: [ids de cosa]}, sin las personas que no
    llevan nada. UNA consulta para todas, nunca una por persona. Sin zona, o sin personas, no consulta. `elecciones`: {uid: {ranura: cosa|None}}."""
    uids = sorted(set(uids))
    if zona is None or not uids:
        return {}
    return {uid: p for (uid, _), p in _puestos(db, uids, [zona], elecciones).items()}


def de_persona(db: Session, uid: int, zona: str | None, elecciones: dict | None = None) -> list[str]:
    """Lo que lleva puesto una persona en `zona`: [ids de cosa] (vacío si nada). Una consulta."""
    return de_varias(db, [uid], zona, None if elecciones is None else {uid: elecciones}).get(uid, [])


def de_zonas(db: Session, uid: int, zonas) -> dict[str, list[str]]:
    """Lo que lleva una persona en cada una de `zonas` (el pasaporte): {zona: [ids de cosa]}, solo las zonas donde lleva algo. Una consulta."""
    return {z: p for (_, z), p in _puestos(db, [uid], list(zonas), None).items()}
