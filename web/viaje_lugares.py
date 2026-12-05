"""Tu viaje V8: la fecha en que cada persona pasa por cada lugar (tabla `pasos_lugar`). Solo se guarda; no se muestra ni sale por la API.
Se llama donde se revisa el viaje (personal: `viaje_estado.revisar` y `para_hoy`; grupo: `viaje_grupo`). Sin nada nuevo es gratis: solo mira
los tramos ya leídos (`ViajeTramo.lugares_km`). Con algo nuevo recalcula TODA la historia del viaje con las corridas guardadas (así sale
también lo anterior a esta versión) y agrega las filas que faltan: la primera fecha se queda. Nunca lanza."""
import logging

import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import viaje as datos_viaje
from dashboard import viaje as v

from . import viaje_km
from .modelos import PasoLugar, ViajeTramo

log = logging.getLogger(__name__)
CERRADO = -1.0   # `lugares_km` de un tramo cerrado que ya se anotó


def pendiente(tramos: list[ViajeTramo], ruta: dict | None, km: float) -> bool:
    """¿Hay algo que anotar? Un tramo cerrado sin anotar, o la ruta en curso (lleva `km`) ya pasó un lugar más allá de lo anotado."""
    if any(t.cerrado and t.lugares_km != CERRADO for t in tramos):
        return True
    abiertos = [t for t in tramos if ruta is not None and not t.cerrado and t.ruta == ruta["id"]]
    if not abiertos:
        return False
    visto = max(t.lugares_km or 0.0 for t in abiertos)
    return any(visto + 1e-6 < p["km"] <= km + 1e-6 for p in ruta["paradas"])


def _anotar(db: Session, tramos: list[ViajeTramo], clave: str, km: float) -> None:
    uids = sorted({t.usuario_id for t in tramos if t.usuario_id is not None})
    acts = viaje_km.de_personas(db, uids, min(t.desde for t in tramos)) if uids else {}
    filas: dict[tuple, PasoLugar] = {}
    for ruta_id in dict.fromkeys(t.ruta for t in tramos):
        pais, ruta = datos_viaje.buscar_ruta(ruta_id, grupo=clave != "p")
        if ruta is None:
            continue
        for vuelta in v.vueltas([t for t in tramos if t.ruta == ruta_id], ruta["km"]):
            aportes = [(f, t.usuario_id, k) for t in vuelta for f, k in v.eventos_de_tramo(
                v.sin_previo(acts.get(t.usuario_id, []), t.desde, t.previo_km), t.desde, t.descuento_km,
                (t.km_fijo or 0.0) if t.cerrado else None)]
            for lugar, fecha, quienes in v.pasos_por_lugar(ruta["paradas"], aportes):
                for u in quienes:
                    filas.setdefault((u, ruta_id, lugar), PasoLugar(usuario_id=u, pais=pais, ruta=ruta_id, clave=clave, lugar=lugar, fecha=fecha))
    if filas:
        ya = db.execute(sa.select(PasoLugar.usuario_id, PasoLugar.ruta, PasoLugar.lugar).where(
            PasoLugar.clave == clave, PasoLugar.usuario_id.in_(sorted({k[0] for k in filas})))).all()
        for k in ya:
            filas.pop(tuple(k), None)
        db.add_all(filas.values())
    for t in tramos:
        t.lugares_km = CERRADO if t.cerrado else km


def piezas_de(db: Session, uid: int) -> list[str]:
    """Las piezas que se suman en el Camino y que esta persona ya ganó (en viajes personales o de grupo), en orden: una consulta."""
    todas = datos_viaje.piezas()
    ids = db.scalars(sa.select(PasoLugar.lugar).where(PasoLugar.usuario_id == uid, PasoLugar.lugar.in_(list(todas))).distinct()).all()
    return v.piezas_de(ids, todas)


def revisar(db: Session, tramos: list[ViajeTramo], clave: str, ruta: dict | None, km: float, commit: bool = False) -> None:
    """Anota lo que falte de un viaje: `tramos` = todos los suyos ya leídos, `clave` = «p» o «g<id>», `ruta` y `km` = la ruta en curso (None
    sin ella) y lo que se lleva en ella. Los tramos de regreso no anotan nada (esos lugares ya salen de la ida). Va en un punto de guardado: si falla se registra, no deja nada a medias y se reintenta otro día."""
    tramos = [t for t in tramos if t.sentido != "regreso"]
    if not tramos or not pendiente(tramos, ruta, km):
        return
    try:
        with db.begin_nested():
            _anotar(db, tramos, clave, km)
    except IntegrityError:   # otra pestaña las anotó al mismo tiempo
        log.info("lugares del viaje (%s): ya se estaban anotando", clave)
        return
    except Exception:   # noqa: BLE001 - ni Hoy ni el viaje dependen de esto
        log.exception("lugares del viaje (%s)", clave)
        return
    if commit:
        try:
            db.commit()
        except Exception:   # noqa: BLE001
            log.exception("lugares del viaje (%s): no se guardaron", clave)
            db.rollback()
