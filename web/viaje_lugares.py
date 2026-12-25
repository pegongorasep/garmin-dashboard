"""Tu viaje V8: la fecha en que cada persona pasa por cada lugar (tabla `pasos_lugar`). Solo se guarda; no se muestra ni sale por la API.
Se llama donde se revisa el viaje (personal: `viaje_estado.revisar` y `para_hoy`; grupo: `viaje_grupo`). Sin nada nuevo es gratis: solo mira
los tramos ya leídos (`ViajeTramo.lugares_km`). Con algo nuevo recalcula TODA la historia del viaje con las corridas guardadas (así sale
también lo anterior a esta versión) y agrega las filas que faltan: la primera fecha se queda. Nunca lanza.
Sello de paso: cada fila NUEVA de un lugar que es el destino de otra ruta del país, con la ruta ya recorrida hasta ahí (`v.rutas_que_completa`), da el
sello de esa ruta (clave «p» o «g<id>»; con sello previo suma una ida: la marca de que se contó es la fila nueva, que es única por lugar, ruta y origen).
Los tramos de antes de esta versión (`pasos_sello` nulo) se revisan una vez hacia atrás: sus filas ya guardadas solo dan los sellos que falten, con la
fecha del paso, sin sumar idas."""
import logging
from collections.abc import Callable

import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import viaje as datos_viaje
from dashboard import viaje as v
from viaje import orden

from . import viaje_km, viaje_largo
from .modelos import Grupo, PasoLugar, Sello, ViajeTramo

log = logging.getLogger(__name__)
CERRADO = -1.0   # `lugares_km` de un tramo cerrado que ya se anotó


def pendiente(tramos: list[ViajeTramo], ruta: dict | None, km: float) -> bool:
    """¿Hay algo que anotar? Un tramo cerrado sin anotar, o la ruta en curso (lleva `km`) ya pasó un lugar más allá de lo anotado."""
    if any(t.cerrado and t.lugares_km != CERRADO or t.pasos_sello is None for t in tramos):
        return True
    abiertos = [t for t in tramos if ruta is not None and not t.cerrado and t.ruta == ruta["id"]]
    if not abiertos:
        return False
    visto = max(t.lugares_km or 0.0 for t in abiertos)
    return any(visto + 1e-6 < p["km"] <= km + 1e-6 for p in ruta["paradas"])


def sumar_sello(db: Session, usuario_id: int, pais: str, ruta: str, clave: str, fecha, sentido: str, nombre: str | None = None,
                n: int = 1, de_paso: bool = False) -> None:
    """Suma `n` idas (o regresos) al sello de la persona en `ruta` y `clave` («p» o «g<id>»); si no lo tenía lo crea (con `nombre` del grupo y
    `fecha`; mínimo una ida, o un regreso, que no debería faltar). Una llegada real (`de_paso` falso) quita la marca «de paso»; un sello nuevo
    de paso la lleva. Si otro hilo lo crea a la vez, el IntegrityError se ignora."""
    regreso = sentido == "regreso"
    columna = Sello.regresos if regreso else Sello.idas
    valores = {columna: columna + n, **({} if regreso or de_paso else {"de_paso": None}),
               **({} if de_paso else {"ultima": fecha, "ultimo_sentido": sentido})}
    if db.execute(sa.update(Sello).where(Sello.usuario_id == usuario_id, Sello.ruta == ruta, Sello.clave == clave).values(valores)).rowcount:
        return
    try:
        with db.begin_nested():
            db.add(Sello(usuario_id=usuario_id, pais=pais, ruta=ruta, clave=clave, grupo_nombre=nombre, fecha=fecha,
                         idas=0 if regreso else max(n, 1), regresos=max(n, 1) if regreso else 0,
                         **({"de_paso": True} if de_paso else {"ultima": fecha, "ultimo_sentido": sentido})))
    except IntegrityError:
        pass


def _sellos_de_paso(db: Session, clave: str, pasos: list) -> None:
    """Da los sellos de `pasos` = [(persona, país, ruta recorrida, lugar, fecha, nueva)]. Un paso nuevo suma una ida al sello que ya había o lo
    crea (con `de_paso`); uno ya guardado (hacia atrás) solo crea el que falta."""
    ganan: dict[tuple, list] = {}
    for u, pais, ruta, lugar, fecha, nueva in sorted(pasos, key=lambda p: p[4]):
        datos = datos_viaje.cargar(pais)
        rutas = datos_viaje.rutas_de_version(datos, datos_viaje.es_caminata(ruta), grupo=clave != "p")
        recorrida = next((r for r in rutas if r["id"] == ruta), None) or datos_viaje.ruta_de(pais, ruta, grupo=clave != "p")
        for destino in v.rutas_que_completa(rutas, recorrida, lugar) if recorrida else []:
            g = ganan.setdefault((u, pais, destino), [fecha, 0])
            g[1] += 1 if nueva else 0
    if not ganan:
        return
    nombre = db.get(Grupo, int(clave[1:])).nombre if clave != "p" and db.get(Grupo, int(clave[1:])) is not None else None
    for (u, pais, destino), (fecha, n) in ganan.items():
        sumar_sello(db, u, pais, destino, clave, fecha, "ida", nombre=nombre, n=n, de_paso=True)


def _anotar(db: Session, tramos: list[ViajeTramo], clave: str, km: float, miembros: Callable | None = None) -> None:
    unidos = miembros() if miembros is not None else None   # group: {member id: day they joined}; None = personal, no filter
    uids = sorted({t.usuario_id for t in tramos if t.usuario_id is not None})
    acts = viaje_km.de_personas(db, uids, min(t.desde for t in tramos)) if uids else {}
    filas: dict[tuple, PasoLugar] = {}
    for ruta_id in dict.fromkeys(t.ruta for t in tramos):
        pais, ruta = datos_viaje.buscar_ruta(ruta_id, grupo=clave != "p")
        if ruta is None:
            continue
        grupo = clave != "p"
        for vuelta in v.vueltas([t for t in tramos if t.ruta == ruta_id], ruta["km"], lambda t: viaje_largo.largo_de(pais, t, grupo)):
            ruta = viaje_largo.de_tramo(pais, vuelta[0], grupo) or ruta   # the stops of this lap: with the length its trip had
            aportes = []
            for t in vuelta:
                mias = v.sin_previo(acts.get(t.usuario_id, []), t.desde, t.previo_km)
                # km carried in from before the route was chosen are dated the day it was chosen (the rule the stamps already follow)
                aportes += [(max(f, t.abierto) if f is not None and t.abierto is not None else f, t.usuario_id, k) for f, k in v.eventos_de_tramo(
                    mias, t.desde, viaje_km.descuento_de(t, mias), (t.km_fijo or 0.0) if t.cerrado else None)]
            presentes = [(t.usuario_id, t.desde) for t in vuelta if not t.cerrado and t.usuario_id is not None]   # in the group now, even with 0 km
            if orden.zone_of(ruta_id) is not None:
                presentes = []   # an ordered stage asks for at least one activity counted in it
            for lugar, fecha, quienes in v.pasos_por_lugar(ruta["paradas"], aportes, presentes):
                for u in quienes:
                    if unidos is not None and (u not in unidos or fecha < unidos[u]):
                        continue   # not in the group now, or the group passed this place while they were out
                    filas.setdefault((u, ruta_id, lugar), PasoLugar(usuario_id=u, pais=pais, ruta=ruta_id, clave=clave, lugar=lugar, fecha=fecha))
    atras = any(t.pasos_sello is None for t in tramos)   # de antes del sello de paso: también se revisan las filas ya guardadas
    pasos = []
    if filas or atras:
        ya = {(u, r, lg): (f, p) for u, r, lg, f, p in db.execute(sa.select(
            PasoLugar.usuario_id, PasoLugar.ruta, PasoLugar.lugar, PasoLugar.fecha, PasoLugar.pais).where(
            PasoLugar.clave == clave, PasoLugar.usuario_id.in_(sorted({k[0] for k in filas} | set(uids)))))}
        for k, fila in list(filas.items()):
            if k in ya:
                del filas[k]
            else:
                pasos.append((k[0], fila.pais, k[1], k[2], fila.fecha, True))
        if atras:
            pasos += [(k[0], pais, k[1], k[2], fecha, False) for k, (fecha, pais) in ya.items()]
        db.add_all(filas.values())
    _sellos_de_paso(db, clave, pasos)
    for t in tramos:
        t.lugares_km = CERRADO if t.cerrado else km
        t.pasos_sello = True


def revisar(db: Session, tramos: list[ViajeTramo], clave: str, ruta: dict | None, km: float, commit: bool = False,
            miembros: Callable | None = None) -> None:
    """Anota lo que falte de un viaje: `tramos` = todos los suyos ya leídos, `clave` = «p» o «g<id>», `ruta` y `km` = la ruta en curso (None
    sin ella) y lo que se lleva en ella. `miembros` (grupo): función que da {persona: día en que entró} de quienes están en el grupo; solo ellos ganan lugares, y solo los que se pasaron desde que entraron. Los tramos de regreso no anotan nada (esos lugares ya salen de la ida). Va en un punto de guardado: si falla se registra, no deja nada a medias y se reintenta otro día."""
    tramos = [t for t in tramos if t.sentido != "regreso"]
    if not tramos or not pendiente(tramos, ruta, km):
        return
    try:
        with db.begin_nested():
            _anotar(db, tramos, clave, km, miembros)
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
