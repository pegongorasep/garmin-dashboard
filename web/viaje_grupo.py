"""Tu viaje de grupo (V5a): `GET /api/grupos/<id>/viaje` (miembros) y `POST /api/grupos/<id>/viaje/elegir` y `.../abandonar` (solo el rol
admin del grupo).
Cada ruta se hace en un `sentido` (ida o regreso) y sus km se guardan aparte en cada uno; el regreso se abre cuando el grupo terminó la ida
de esa ruta (las de vuelta completa no lo tienen).
Suman los km de todos los miembros no pausados desde que empieza el viaje o desde que entran; cada quien es un tramo (`ViajeTramo`).
Nunca sale una fecha ni una actividad: solo km por persona y quiénes corren en el mapa (`peloton`). El único id de usuario que sale es el
de la dirección de la foto (`/perfil/foto/<id>`, que los compañeros ya ven) de quienes siguen en el grupo sin pausar. La llegada se detecta al abrir (`revisar`) y es idempotente
(bloquea la fila del viaje). Los ganchos (`entra`, `cierra`, `borrar`) los llaman grupos.py y cuenta.py y no hacen nada sin viaje.
Los sellos se escriben aquí (clave `g<id>`) y nunca se borran con el grupo.
Hoy (`ui.viajes_grupo`): `para_hoy` arma una tarjeta por cada grupo con viaje en curso o recién llegado, y de paso revisa la llegada."""
import logging
from collections.abc import Callable
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import viaje as datos_viaje
from dashboard import viaje as v
from dashboard.fechas import lunes
from viaje import orden

from .atleta import crudo_de
from . import grupos, hora, perfil, premios, tubo, vestuario, viaje_etapas, viaje_etapas_grupo, viaje_km, viaje_largo, viaje_lugares, viaje_niveles
from .deps import actual, formulario, get_db
from .moderation.hidden import hidden_for
from .modelos import Ajustes, Grupo, MiembroGrupo, Sello, Usuario, Viaje, ViajeTramo
from .viaje import (SEMANAS_META, _lado, _num, _t, filas_viaje, id_de_version, pasaporte, respuesta_viaje, texto_algo_mas_largo, texto_zona_terminada, textos_viaje, version_de,
                    version_pedida)
from .viaje_estado import (AUTO_AVISO_DIAS, AUTO_CAMBIO_DIAS, AUTO_DIAS_GRUPO, auto_cambiable, marcar_nuevos, proxima_ruta, rutas_inscritas, sentido_de,
                           trae_de, vista_hoy)
from .viaje_estado import viaje_de as viaje_personal

log = logging.getLogger(__name__)
router = APIRouter()
_SIN_CACHE = {"Cache-Control": "no-store"}
COLORES = 12   # display cap: groups made when the limit was 12 keep all their people (`grupos.MAX_MIEMBROS` = 6 only stops new entries)
EN_ESCENAS, EN_MAPA = 6, 3   # cuántos corredores salen como máximo en las escenas y en el mapa (el resto, «+N»)
DIAS_INCLUYE = 3   # «Incluye N km que hiciste antes de que hubiera ruta» only the first days of the route
DIAS_LLEGO = 3   # en Hoy, «¡Llegaron!» se quita solo pasados estos días desde la última llegada


def hoy_de(request: Request, db: Session, usuario) -> date:
    return hora.hoy_de(request.app.state.reloj, crudo_de(db, usuario))


def viaje_de(db: Session, grupo_id: int, bloquear: bool = False) -> Viaje | None:
    """`bloquear`: toma la fila hasta el commit (todo lo que abre o cierra tramos), para que dos a la vez no dejen dos abiertos."""
    q = select(Viaje).where(Viaje.grupo_id == grupo_id)
    viaje = db.scalar(q.with_for_update().execution_options(populate_existing=True) if bloquear else q)
    if viaje is not None and viaje.pais in orden.TRIPS and not viaje_etapas_grupo.tiene(db.get(Grupo, grupo_id)):
        viaje_etapas_grupo.apagar(db, viaje)   # the group's switch is off: the app of today must not see the ordered trip (nothing is lost)
    return viaje


def ruta_de(pais: str, ruta_id: str | None, idioma: str = "es") -> dict | None:
    """Una ruta de grupo o, si no, una personal del país (el grupo puede elegir las dos). Las de grupo mandan si el id se repite."""
    if not ruta_id or (pais not in datos_viaje.PAISES and pais not in orden.TRIPS):
        return None
    return datos_viaje.ruta_de(pais, ruta_id, grupo=True, idioma=idioma) or datos_viaje.ruta_de(pais, ruta_id, idioma=idioma)


def _rutas_del_pais(pais: str, idioma: str = "es", caminata: bool = False, personas: int | None = None) -> list[dict]:
    """The routes the group can pick in a country, in one version (running or walking). With `personas` (the members at that moment, all of
    them) each group route measures what the trip would: its km per person times the people. The personal ones (the Camino's) keep their own."""
    p = datos_viaje.cargar(pais, idioma)
    sufijo = "_caminata" if caminata else ""
    ids = {r["id"] for r in p["grupo" + sufijo]}
    grupo = [datos_viaje.escalar_ruta(r, r["km"] * personas) if personas else r for r in p["grupo" + sufijo]]
    return grupo + [r for r in p["rutas" + sufijo] if r["id"] not in ids]


def km_del_viaje(pais: str, ruta_id: str, personas: int) -> float:
    """What a group trip on this route measures when it starts with `personas` members: km per person x people (a route only the personal list
    has keeps its own length)."""
    ruta = datos_viaje.ruta_de(pais, ruta_id, grupo=True)
    return ruta["km"] * max(1, personas) if ruta is not None else datos_viaje.ruta_de(pais, ruta_id)["km"]


def _ruta_actual(viaje: Viaje, tramos: list[ViajeTramo], idioma: str = "es") -> dict | None:
    """The route of the trip in progress with the length it started with: the one stored on its tramos (the last of the lap; null = from before the
    levels). With no tramo, the catalog one."""
    propios = _de_la_ruta(tramos, viaje.ruta, sentido_de(viaje))
    if not propios:
        return ruta_de(viaje.pais, viaje.ruta, idioma)
    return viaje_largo.de_tramo(viaje.pais, propios[-1], True, idioma)


def _largo(pais: str, t: ViajeTramo) -> float:
    return viaje_largo.largo_de(pais, t, True)


def _rutas_vigentes(pais: str, tramos: list[ViajeTramo], rutas: list, idioma: str = "es", terminada: dict | None = None) -> list:
    """The routes of the picker as this group's trips measure them: one with a lap in progress (open or with saved km) keeps the length that
    lap started with, whatever the group is today. The rest measure what a trip started now would. `terminada`: the route of the trip that
    just arrived with the length it had: its row says that too, however the group changed since (C5-53)."""
    salida = []
    for r in rutas:
        if terminada is not None and r["id"] == terminada["id"]:
            salida.append({**terminada, "nivel": r.get("nivel")})
            continue
        propios = [t for t in tramos if t.ruta == r["id"] and sentido_de(t) == "ida" and not t.terminado]
        abiertos = [t for t in propios if not t.cerrado]
        if abiertos:
            km_ruta, en_curso = abiertos[-1].km_ruta, True
        else:
            _, en_curso, km_ruta = viaje_largo.vuelta_abierta(pais, propios, True)
        vigente = viaje_largo.ruta_en(pais, r["id"], km_ruta, True, idioma) if en_curso else None
        salida.append({**vigente, "nivel": r.get("nivel")} if vigente is not None else r)
    return salida


class _Datos:
    """Lo que hace falta para contar: los tramos del viaje, los km de cada persona y (si se pide) los miembros. Pocas consultas fijas."""

    def __init__(self, db: Session, viaje: Viaje | None, grupo_id: int, hoy: date | None = None, miembros: bool = False, viewer: int | None = None):
        self.ocultos: set[int] = hidden_for(db, viewer).people if viewer is not None else set()   # blocked/reported people: no face or name for `viewer`; their km still count
        self.tramos: list[ViajeTramo] = self.leer_tramos(db, viaje)
        self.miembros = grupos.miembros_de(db, grupo_id) if miembros else []
        activos = {u.id for m, u in self.miembros if not m.pausado}
        self.fotos: dict[int, str] = {}   # la llena `armar`
        self.relojes: set[int] = set()   # quiénes tienen Garmin conectado (con `fotos`)
        self.mascotas: dict[int, str] = {}   # la mascota elegida de cada quien en la zona del viaje (con `viste`; una sola consulta)
        self.viste: dict[int, list[str]] = {}   # lo que lleva puesto cada quien en la zona del viaje (la llena quien arma; una sola consulta)
        uids = {t.usuario_id for t in self.tramos if not t.cerrado and t.usuario_id is not None} | activos
        desdes = [t.desde for t in self.tramos if not t.cerrado] + ([hoy - timedelta(days=27)] if hoy and activos else [])
        self.acts = viaje_km.de_personas(db, uids, min(desdes)) if uids and desdes else {}

    @staticmethod
    def leer_tramos(db: Session, viaje: Viaje | None) -> list[ViajeTramo]:
        if viaje is None:
            return []
        return list(db.scalars(select(ViajeTramo).where(ViajeTramo.viaje_id == viaje.id).order_by(ViajeTramo.id)
                               .execution_options(populate_existing=True)))

    def km_vivo(self, t: ViajeTramo) -> float:
        """Km de un tramo: el fijo, o lo hecho desde su fecha menos su descuento."""
        return v.km_tramo(self.suyas(t), t.desde, self.descuento(t), t.km_fijo)

    def descuento(self, t: ViajeTramo) -> float:
        """The discount of a tramo that can still be spent (see `viaje_km.descuento_de`)."""
        return viaje_km.descuento_de(t, self.suyas(t))

    def gastado(self, t: ViajeTramo) -> float:
        """What the next tramo of that person inherits (`viaje_km.gastado_de`: without the leftovers kept saved)."""
        return viaje_km.gastado_de(t, self.suyas(t))

    def suyas(self, t: ViajeTramo) -> list:
        """Las actividades que pueden contar en un tramo (sin lo que ya estaba hecho el día en que se abrió)."""
        return v.sin_previo(self.acts.get(t.usuario_id, []), t.desde, t.previo_km)


def _de_la_ruta(tramos: list[ViajeTramo], ruta: str, sentido: str) -> list[ViajeTramo]:
    """Los tramos que cuentan para la vuelta en curso de esa ruta en ese sentido (los de vueltas ya terminadas no)."""
    return [t for t in tramos if t.ruta == ruta and sentido_de(t) == sentido and not t.terminado]


def _terminadas(tramos: list[ViajeTramo], sentido: str) -> set:
    """Las rutas que el grupo ha completado en ese sentido en este viaje."""
    return {t.ruta for t in tramos if t.terminado and sentido_de(t) == sentido}


def _idas_selladas(db: Session, grupo_id: int) -> set:
    """Las rutas cuya ida tiene sello de este grupo (en la cuenta de quien sea)."""
    return set(db.scalars(select(Sello.ruta).where(Sello.clave == f"g{grupo_id}", Sello.idas >= 1).distinct()))


def puede_regreso(pais: str, ruta: dict, idas_hechas: set) -> bool:
    """El regreso se abre cuando el grupo terminó la ida de esa ruta (`idas_hechas`: tramos terminados o sello `g<id>`); las rutas de vuelta
    completa no lo tienen."""
    return v.tiene_regreso(datos_viaje.cargar(pais)["inicio"]["id"], ruta) and ruta["id"] in idas_hechas


def _cruce(viaje: Viaje, d: _Datos) -> dict | None:
    ruta = _ruta_actual(viaje, d.tramos)
    if ruta is None:
        return None
    propios = _de_la_ruta(d.tramos, viaje.ruta, sentido_de(viaje))
    fijos = sum(t.km_fijo or 0.0 for t in propios if t.cerrado)
    eventos = []
    for t in propios:
        if not t.cerrado:
            eventos += [(f, t.usuario_id or 0, t.id, km) for f, km in v.eventos_netos(d.suyas(t), t.desde, d.descuento(t))]
    cr = v.llegada_grupo(fijos, eventos, ruta["km"])
    return {**cr, "ruta": ruta} if cr is not None else None


def _miembros_desde(db: Session, grupo_id: int) -> dict[int, date]:
    """Who is in the group right now -> the day they joined, minus one (dates are local, `unido` is UTC). What the group wins goes only to
    them: membership decides, not an open tramo, so someone who paused sharing is still a member."""
    filas = db.execute(select(MiembroGrupo.usuario_id, MiembroGrupo.unido).where(MiembroGrupo.grupo_id == grupo_id))
    return {u: f.date() - timedelta(days=1) for u, f in filas}


def _revisar(db: Session, viaje: Viaje, d: _Datos, hoy: date | None) -> dict | None:
    """Si ya se cruzó la meta: fija los km de todos (la actividad que cruza se recorta), marca la vuelta como terminada, deja el viaje sin
    ruta y da el sello (fecha de esa actividad) a quien está en el grupo (quien ya salió no gana nada nuevo); si ya lo tenía, le suma una ida o un regreso. Con dos aperturas a
    la vez, la segunda ve la fila ya cambiada."""
    if viaje_etapas_grupo.es_orden(viaje):
        return viaje_etapas_grupo.revisar(db, viaje, d, hoy)
    if viaje.ruta is None or _cruce(viaje, d) is None:
        return None
    db.flush()
    bloq = db.scalar(select(Viaje).where(Viaje.id == viaje.id).with_for_update().execution_options(populate_existing=True))
    d.tramos = d.leer_tramos(db, bloq)
    if bloq.ruta is None:
        return None
    cr = _cruce(bloq, d)
    if cr is None:
        return None
    ruta, sentido = bloq.ruta, sentido_de(bloq)
    if sentido == "ida":   # annotate the places while everybody present still has an open tramo (0-km members get them too)
        km_vivo = sum(d.km_vivo(t) for t in _de_la_ruta(d.tramos, ruta, "ida"))
        viaje_lugares.revisar(db, d.tramos, f"g{bloq.grupo_id}", cr["ruta"], km_vivo,
                              miembros=lambda: _miembros_desde(db, bloq.grupo_id))
    presentes = {t.usuario_id for t in _de_la_ruta(d.tramos, ruta, sentido) if not t.cerrado and t.usuario_id is not None}
    km_de: dict[int, float] = {}
    for t in _de_la_ruta(d.tramos, ruta, sentido):
        if not t.cerrado:
            t.km_fijo = cr["aportes"].get(t.id, 0.0)
            t.cerrado = True
        t.terminado = True
        if t.usuario_id is not None:
            km_de[t.usuario_id] = km_de.get(t.usuario_id, 0.0) + (t.km_fijo or 0.0)
    bloq.ruta = bloq.sentido = None
    fecha = cr["fecha"] or hoy or bloq.desde
    bloq.llegada = fecha   # la de esta vuelta (el sello guarda la primera)
    clave = f"g{bloq.grupo_id}"
    miembros = _miembros_desde(db, bloq.grupo_id)
    # no minimum km: whoever is in the group at arrival (even paused). Someone who already left gets nothing new; what they won before stays
    uids = [u for u, km in km_de.items() if (km > 0 or u in presentes) and u in miembros]
    nombre = db.get(Grupo, bloq.grupo_id).nombre
    for u in uids:   # sin idas si entró después de la ida (el regreso crea el sello solo con regresos)
        viaje_lugares.sumar_sello(db, u, bloq.pais, ruta, clave, fecha, sentido, nombre=nombre)
    db.flush()
    return {"ruta": ruta, "fecha": fecha}


def _lugares(db: Session, viaje: Viaje, d: _Datos) -> None:
    """Anota por qué lugares ha pasado cada quien (ver `viaje_lugares`; solo cuenta la ida). Sin nada nuevo no consulta ni escribe."""
    ruta = _ruta_actual(viaje, d.tramos) if sentido_de(viaje) != "regreso" else None
    km = sum(d.km_vivo(t) for t in _de_la_ruta(d.tramos, viaje.ruta, "ida")) if ruta else 0.0
    viaje_lugares.revisar(db, d.tramos, f"g{viaje.grupo_id}", ruta, km, miembros=lambda: _miembros_desde(db, viaje.grupo_id))


def revisar(db: Session, grupo_id: int, hoy: date | None = None, commit: bool = True) -> dict | None:
    """Detecta la llegada del grupo (idempotente) y anota los lugares. Devuelve {ruta, fecha} la primera vez y None después."""
    viaje = viaje_de(db, grupo_id)
    if viaje is None:
        return None
    d = _Datos(db, viaje, grupo_id)
    r = _revisar(db, viaje, d, hoy)
    _lugares(db, viaje, d)
    if commit:
        db.commit()
    return r


REPORTE_RUTAS = ("vuelta", "vuelta_holanda")   # the long group routes that may get shorter (docs/PLAN_RUTAS_CAMINATA.md, R2)


def reporte(db: Session) -> str:
    """Counts only, for `web.cli grupos-reporte` (never names, emails or ids): groups by member count and, per long route, one line per group
    whose current trip is on it with the km advanced. Writes nothing."""
    por_grupo = dict(db.execute(select(MiembroGrupo.grupo_id, func.count()).group_by(MiembroGrupo.grupo_id)).all())
    tamanos: dict[int, int] = {}
    for n in por_grupo.values():
        tamanos[n] = tamanos.get(n, 0) + 1
    filas = [f"grupos: {len(por_grupo)}", "por tamaño (personas: grupos)"] + [f"  {n}: {c}" for n, c in sorted(tamanos.items())]
    for ruta in REPORTE_RUTAS:
        viajes = list(db.scalars(select(Viaje).where(Viaje.grupo_id.is_not(None), Viaje.ruta == ruta, Viaje.abandonado.is_not(True))))
        filas.append(f"{ruta}: {len(viajes)} grupos con viaje en curso")
        for viaje in viajes:
            d = _Datos(db, viaje, viaje.grupo_id)
            km = sum(d.km_vivo(t) for t in _de_la_ruta(d.tramos, ruta, sentido_de(viaje)))
            filas.append(f"  km avanzados: {km:.1f}")
    return "\n".join(filas)


# --- ganchos (grupos.py y cuenta.py): no hacen nada si el grupo no tiene viaje ---------------------------------------------------

def _hoys(db: Session, uids, hoy: date, ahora: datetime | Callable | None) -> dict[int, date]:
    """El «hoy» de cada persona en su zona (una consulta a `Ajustes` para todas). Sin `ahora` (reloj o instante), todas con el `hoy` dado."""
    uids = list(dict.fromkeys(uids))
    if ahora is None or not uids:
        return {u: hoy for u in uids}
    crudos = dict(db.execute(select(Ajustes.usuario_id, Ajustes.config).where(Ajustes.usuario_id.in_(uids))).all())
    return {u: hora.hoy_de(ahora, crudos.get(u)) for u in uids}


def _km_de_hoy(db: Session, hoys: dict[int, date]) -> dict[int, float]:
    """Km corridos en su propio «hoy» por cada persona de `hoys` ({usuario_id: fecha})."""
    if not hoys:
        return {}
    return {u: sum(km for f, km in acts if f == hoys[u]) for u, acts in viaje_km.de_personas(db, hoys, min(hoys.values())).items()}


def primera_parada_km(pais: str, ruta: dict, sentido: str) -> float | None:
    """Where the first place of a route after the start is, measured with the route as the trip stores it (in its direction). None without stops."""
    if sentido == "regreso":
        _, ruta = v.al_reves(datos_viaje.cargar(pais)["inicio"], ruta)
    return ruta["paradas"][0]["km"] if ruta["paradas"] else None


def _crecer(db: Session, viaje: Viaje, propios: list[ViajeTramo], miembros: int) -> tuple[float | None, dict | None]:
    """A new member joins a trip on its way: (length the new tramo gets, chat line or None). Until the group reaches the first stop the trip grows
    to km per person x members, never shrinks, and the new length is written on the tramos of the lap (line «crece»); after it the trip is
    fixed (line «fijo»). A trip from before the levels (`km_ruta` null) or on a route only the personal list has never changes."""
    km_ruta = propios[-1].km_ruta if propios else None
    de_grupo = datos_viaje.ruta_de(viaje.pais, viaje.ruta, grupo=True)
    if km_ruta is None or de_grupo is None:
        return km_ruta, None
    primera = primera_parada_km(viaje.pais, viaje_largo.ruta_en(viaje.pais, viaje.ruta, km_ruta, True), sentido_de(viaje))
    hecho = sum(_Datos(db, viaje, viaje.grupo_id).km_vivo(t) for t in propios)
    if primera is None or hecho >= primera - 1e-9:
        return km_ruta, {"tipo": "fijo"}
    nuevo = max(km_ruta, round(de_grupo["km"] * miembros, 3))
    if nuevo <= km_ruta + 1e-9:
        return km_ruta, None
    for t in propios:
        t.km_ruta = nuevo
    return nuevo, {"tipo": "crece", "km": nuevo, "pp": de_grupo["km"]}


def entra(db: Session, grupo_id: int, usuario_id: int, hoy: date, ahora: datetime | Callable | None = None, nuevo: bool = False,
          vuelve: bool = False) -> None:
    """Entró al grupo o volvió de una pausa: si el viaje está en camino y no tiene tramo abierto, abre uno desde su hoy con lo ya hecho hoy.
    Con `ahora` (el reloj de la app) el hoy es el de `usuario_id`; sin él, el `hoy` dado. `nuevo` (joined the group, not back from a pause): the
    trip grows with them until the group reaches its first stop, and the chat says so either way (`_crecer`)."""
    viaje = viaje_de(db, grupo_id, bloquear=True)
    if viaje is None or viaje.ruta is None:
        return
    if db.scalar(select(ViajeTramo.id).where(ViajeTramo.viaje_id == viaje.id, ViajeTramo.usuario_id == usuario_id,
                                             ViajeTramo.cerrado.is_(False))) is not None:
        return
    suyo = _hoys(db, [usuario_id], hoy, ahora)
    propios = _de_la_ruta(_Datos.leer_tramos(db, viaje), viaje.ruta, sentido_de(viaje))
    km_ruta = propios[-1].km_ruta if propios else None
    aviso = None
    ordenado = viaje_etapas_grupo.es_orden(viaje)   # an ordered stage has the team length: nobody joining grows it
    if ordenado:
        km_ruta = km_ruta or viaje_etapas_grupo.largo_equipo(viaje, propios, viaje.ruta)
    elif nuevo:
        km_ruta, aviso = _crecer(db, viaje, propios, len(grupos.miembros_de(db, grupo_id)))
    tramo = ViajeTramo(viaje_id=viaje.id, ruta=viaje.ruta, usuario_id=usuario_id, desde=suyo[usuario_id], descuento_km=0.0,
                       previo_km=_km_de_hoy(db, suyo)[usuario_id], sentido=viaje.sentido, km_ruta=km_ruta, abierto=suyo[usuario_id] if ordenado else None)
    db.add(tramo)
    db.flush()
    if aviso is not None:
        from . import chat   # here: `chat` imports `avisos`, which imports this module
        aviso = {**aviso, "vuelve": True} if vuelve else aviso   # rejoining: the line says «is back»
        chat.linea_de_viaje(db, grupo_id, usuario_id, aviso, f"entra:{grupo_id}:{usuario_id}:{tramo.id}")


def cierra(db: Session, grupo_id: int, usuario_id: int) -> None:
    """Va a salir, pausar o lo quitan (o borra su cuenta): primero se mira si el grupo ya llegó y luego se fijan sus km, antes de quitarlo."""
    viaje = viaje_de(db, grupo_id, bloquear=True)
    if viaje is None:
        return
    revisar(db, grupo_id, commit=False)
    abiertos = list(db.scalars(select(ViajeTramo).where(ViajeTramo.viaje_id == viaje.id, ViajeTramo.usuario_id == usuario_id,
                                                        ViajeTramo.cerrado.is_(False))))
    for t in abiertos:
        acts = v.sin_previo(viaje_km.de_persona(db, usuario_id, t.desde), t.desde, t.previo_km)
        t.km_fijo = round(v.km_tramo(acts, t.desde, viaje_km.descuento_de(t, acts)), 3)
        t.cerrado = True
    db.flush()


def borrar(db: Session, grupo_id: int) -> None:
    """Se borra el grupo: se va su viaje con sus tramos. Los sellos y las fechas de paso NO se tocan (son de cada persona; antes de borrar,
    `cierra` ya las anotó)."""
    viaje = viaje_de(db, grupo_id)
    if viaje is None:
        return
    db.execute(delete(ViajeTramo).where(ViajeTramo.viaje_id == viaje.id))
    db.execute(delete(Viaje).where(Viaje.id == viaje.id))


# --- iniciar, cambiar y abandonar --------------------------------------------------------------------------------------------------

def _marca(viaje: Viaje, ruta_id: str, hoy: date, sentido: str, km_ruta: float | None) -> ViajeTramo:
    """Si al elegir la ruta nadie está compartiendo, no se abre ningún tramo: este, vacío y sin persona, deja dicho que el grupo la empezó
    (su escena de salida no se vuelve a esconder al cambiar de ruta)."""
    return ViajeTramo(viaje_id=viaje.id, ruta=ruta_id, usuario_id=None, desde=hoy, descuento_km=0.0, km_fijo=0.0, cerrado=True,
                      lugares_km=viaje_lugares.CERRADO, sentido=sentido, km_ruta=km_ruta)


def elegir(db: Session, grupo_id: int, pais: str, ruta_id: str, hoy: date, sentido: str = "ida", ahora: datetime | Callable | None = None,
           previa: list | None = None) -> None:
    """Inicia el viaje, cambia de ruta o de sentido, o empieza la siguiente tras llegar o abandonar (nunca empieza sola). ValueError si el país,
    la ruta o el sentido no existen, o si se pide un regreso que aún no está abierto. Al cambiar se fijan los km de cada tramo y se abre otro con el mismo `desde` y descuento = lo ya gastado; así, al volver a una
    ruta se sigue donde se iba. Sin tramos abiertos (inicio, tras llegar o tras abandonar): `desde` = hoy y, si el viaje ya existía, sin lo ya
    hecho hoy (`previo_km`). `hoy` es el de quien actúa (el viaje y la revisión); con `ahora` (el reloj de la app) cada tramo nuevo usa el hoy de
    SU persona (su zona); sin él, todos el `hoy` dado. Con `previa` (una lista) NO escribe nada: no bloquea, no hace flush ni revisa, y deja en la lista
    los tramos nuevos y las actividades con que se contaron (`previa_cambio` los lee y luego suelta lo cambiado en memoria)."""
    solo_leer = previa is not None
    if pais in orden.TRIPS:   # an ordered trip has its own module (and no preview: nothing is promised for a stage)
        if solo_leer:
            raise ValueError("sin previa")
        return viaje_etapas_grupo.elegir(db, grupo_id, pais, ruta_id, hoy, "caminar" if datos_viaje.es_caminata(ruta_id) else "correr", ahora)
    ruta = ruta_de(pais, ruta_id)
    if ruta is None or sentido not in v.SENTIDOS:
        raise ValueError("ruta desconocida")
    viaje = viaje_de(db, grupo_id, bloquear=not solo_leer)
    if not solo_leer and viaje_etapas_grupo.es_orden(viaje) and viaje.pais != pais:
        viaje_etapas_grupo.dejar(db, grupo_id, pais)   # leaving an ordered trip: its stage under way stays saved
    if viaje is None and sentido == "regreso":
        raise ValueError("sin regreso")
    miembros = grupos.miembros_de(db, grupo_id)
    activos = [u.id for m, u in miembros if not m.pausado]
    if viaje is None:
        viaje = Viaje(grupo_id=grupo_id, pais=pais, ruta=ruta_id, desde=hoy, sentido=sentido)
        if not solo_leer:
            db.add(viaje)
            db.flush()
        suyos = _hoys(db, activos, hoy, ahora)
        km_ruta = km_del_viaje(pais, ruta_id, len(miembros))   # fixed now: nobody joining or leaving moves it
        inicios = _inicio_semana(db, miembros, activos, suyos)   # the first trip starts with what each one has done this week
        nuevos = [ViajeTramo(viaje_id=viaje.id, ruta=ruta_id, usuario_id=u, desde=inicios[u], descuento_km=0.0, sentido=sentido, abierto=suyos[u],
                             km_ruta=km_ruta) for u in activos]
        if not solo_leer:
            db.add_all(nuevos)
        if not activos:
            if not solo_leer:
                db.add(_marca(viaje, ruta_id, hoy, sentido, km_ruta))
        else:
            acts = viaje_km.de_personas(db, activos, min(inicios.values()))
            _topar_sobrantes(acts, [], nuevos, viaje_largo.ruta_en(pais, ruta_id, km_ruta, True) or ruta)
            if solo_leer:
                previa.extend([nuevos, acts])
        if not solo_leer:
            db.flush()
        return
    d = _Datos(db, viaje, grupo_id)
    if not solo_leer:
        _revisar(db, viaje, d, hoy)   # primero: la ida que se acaba de terminar ya abre su regreso
    if viaje.pais != pais:   # otro país solo al llegar (sin ruta en curso): lo hecho y los sellos de antes se quedan donde estaban
        if viaje.ruta is not None:
            raise ValueError("otro país")
        viaje.pais = pais
    if sentido == "regreso" and not puede_regreso(pais, ruta, _terminadas(d.tramos, "ida") | _idas_selladas(db, grupo_id)):
        raise ValueError("sin regreso")
    if viaje.ruta == ruta_id and sentido_de(viaje) == sentido:
        if solo_leer:
            return
        for t in d.tramos:   # choosing the route already open CONFIRMS it: nobody is left to change it (the km stay as they are)
            if not t.cerrado:
                t.auto_inicio = False
        db.flush()
        return
    seguir: dict[int, ViajeTramo] = {}
    for t in d.tramos:
        if not t.cerrado:
            auto = auto_cambiable(t, hoy)
            t.km_fijo = 0.0 if auto else round(d.km_vivo(t), 3)   # started by the system: its km all move to the route now chosen
            t.cerrado = True
            seguir[t.usuario_id] = t
    if not seguir and viaje.ruta is None and not viaje.abandonado:
        seguir = _tras_llegar(db, d, activos)
    suyos = _hoys(db, activos, hoy, ahora)
    inicios = _inicio_semana(db, miembros, activos, suyos)
    con_historia = {t.usuario_id for t in d.tramos}   # somebody with no tramo in this group's trips starts with this week; the rest as before
    hechos = _km_de_hoy(db, {u: suyos[u] for u in activos if u not in seguir and u in con_historia})
    # the length of this trip: the one of the lap already in progress on this route (what was walked belongs to it) or, with none, km per person x
    # everybody in the group right now; either way fixed from here to the arrival
    cerrados = [t for t in _de_la_ruta(d.tramos, ruta_id, sentido) if t.cerrado]
    _, en_curso, km_ruta = viaje_largo.vuelta_abierta(pais, cerrados, True)
    if not en_curso:
        km_ruta = km_del_viaje(pais, ruta_id, len(miembros))
    nuevos: list[ViajeTramo] = []
    for u in activos:
        ant = seguir.get(u)
        if ant is None and u not in con_historia:
            desde, descuento, previo = inicios[u], 0.0, None
        else:
            desde, descuento, previo = v.siguiente_tramo(ant, suyos[u], hechos.get(u, 0.0), d.gastado(ant) if ant is not None else None)
            if ant is not None and ant.terminado:   # what is left after an arrival counts only from this week: older km are not carried in
                viejo = v.eventos_netos(v.sin_previo(d.acts.get(u, []), desde, previo), desde, descuento)
                descuento += sum(km for f, km in viejo if f < lunes(suyos[u]))
        nuevos.append(ViajeTramo(viaje_id=viaje.id, ruta=ruta_id, usuario_id=u, desde=desde, descuento_km=descuento, previo_km=previo,
                                 sentido=sentido, abierto=suyos[u], km_ruta=km_ruta))
    ruta_nueva = viaje_largo.ruta_en(pais, ruta_id, km_ruta, True) or ruta
    faltan = [t.usuario_id for t in nuevos if t.usuario_id not in d.acts]
    if faltan:
        d.acts.update(viaje_km.de_personas(db, faltan, min(t.desde for t in nuevos)))
    _topar_sobrantes(d.acts, [t for t in _de_la_ruta(d.tramos, ruta_id, sentido) if t.cerrado], nuevos, ruta_nueva)
    if solo_leer:
        previa.extend([nuevos, d.acts])
        return
    db.add_all(nuevos)
    if not activos:
        db.add(_marca(viaje, ruta_id, hoy, sentido, km_ruta))
    viaje.ruta = ruta_id
    viaje.sentido = sentido
    viaje.abandonado = False
    db.flush()
    revisar(db, grupo_id, hoy, commit=False)


def _inicio_semana(db: Session, miembros: list, activos: list[int], suyos: dict[int, date]) -> dict[int, date]:
    """Where a trip that starts now begins counting for each active member who has nothing to inherit: Monday of this week in their own time
    zone, but not before the day they joined the group (their local day) and never after their today. Docs/PLAN_NIVELES_RUTAS.md, T1."""
    if not activos:
        return {}
    crudos = dict(db.execute(select(Ajustes.usuario_id, Ajustes.config).where(Ajustes.usuario_id.in_(activos))).all())
    unidos = {u.id: m.unido for m, u in miembros}
    salida = {}
    for u in activos:
        entro = hora.local(unidos[u], hora.zona_de(crudos.get(u))).date()
        salida[u] = min(suyos[u], max(lunes(suyos[u]), entro))
    return salida


def _topar_sobrantes(acts: dict, cerrados: list[ViajeTramo], nuevos: list[ViajeTramo], ruta: dict) -> None:
    """Caps the km the new tramos carry in (leftovers or this week's), as one group: the route is never completed by them alone
    (`v.tope_sobrante` with the group's total). Each member keeps its share of what fits (`traido_km`); the rest stays saved for the next
    route (`retenido_km`). `acts` = {user: activities}; `cerrados` = the closed tramos already on this route and direction."""
    sobrantes = {}
    for t in nuevos:
        sobra = v.km_tramo(v.sin_previo(acts.get(t.usuario_id, []), t.desde, t.previo_km), t.desde, t.descuento_km)
        if sobra > 0:
            sobrantes[id(t)] = (t, sobra)
    total = sum(s for _, s in sobrantes.values())
    if total <= 0:
        return
    previos = sum(t.km_fijo or 0.0 for t in cerrados)
    usado, _retenido = v.tope_sobrante(total, ruta["km"], previos)
    for t, sobra in sobrantes.values():
        t.traido_km = round(sobra * usado / total, 3)
        t.retenido_km = round(sobra - t.traido_km, 3)


def previa_cambio(db: Session, grupo_id: int, pais: str, ruta_id: str, hoy: date) -> dict | None:
    """What the group would have if it changed to `ruta_id` today: {km: what it starts with on that route, guardados: the part kept saved
    for the next one}. READ-ONLY (it is called from a GET): it runs the same `elegir` arithmetic with `previa`, which never writes, and drops
    the in-memory changes afterwards. None if the route cannot be chosen."""
    resultado: list = []
    try:
        with db.no_autoflush:
            elegir(db, grupo_id, pais, ruta_id, hoy, "ida", previa=resultado)
            if not resultado:
                return None
            nuevos, acts = resultado
            km = 0.0
            for t in nuevos:
                suyas = v.sin_previo(acts.get(t.usuario_id, []), t.desde, t.previo_km)
                km += v.km_tramo(suyas, t.desde, viaje_km.descuento_de(t, suyas), t.km_fijo)
            return {"km": round(km, 1), "guardados": round(sum(t.retenido_km or 0.0 for t in nuevos), 1)}
    except ValueError:
        return None
    finally:
        for obj in list(db.dirty):   # what the simulation changed in memory (closed tramos, the route) is never written
            db.expire(obj)


def recomendada_de_grupo(pendientes: list, ritmo_defecto: float, ritmo_real: float, tras_llegar: bool = False) -> str:
    """The route marked «Recomendada» for a group. Today's rule (closest to `SEMANAS_META` weeks at the group's pace with defaults), except
    for a group whose REAL recent pace (`ritmo_real`, km a week of the last 28 days; 0 = no data, keep the rule) would need more than
    `SEMANAS_META` weeks for it: then the shortest pending route. After an arrival (`tras_llegar`) with real pace data: the LONGEST pending
    route that pace finishes in `SEMANAS_META` weeks (the shortest when none fits); `auto_iniciar` starts that same route."""
    if tras_llegar and ritmo_real > 0:
        return v.mas_larga_que_cabe(pendientes, ritmo_real, SEMANAS_META)
    recomendada = v.recomendada(pendientes, ritmo_defecto, SEMANAS_META)
    km = next(r["km"] for r in pendientes if r["id"] == recomendada)
    if ritmo_real > 0 and km / ritmo_real > SEMANAS_META + 1e-9:
        return min(pendientes, key=lambda r: r["km"])["id"]
    return recomendada


def auto_iniciar(db: Session, grupo_id: int, hoy: date) -> bool:
    """Behaviour: after an ARRIVAL (never for a group that never chose, nor after abandoning on purpose), if `AUTO_DIAS_GRUPO` full days pass
    without a route, starts the recommended next one (same version as the one just finished, with the capped leftovers of `elegir`), marks
    its tramos `auto_inicio` and writes ONE chat line «the trip to X started (nobody had chosen)». Idempotent. True if it started one."""
    viaje = viaje_de(db, grupo_id)
    if viaje is None or viaje.ruta is not None or viaje.abandonado or viaje.llegada is None or (hoy - viaje.llegada).days <= AUTO_DIAS_GRUPO \
            or viaje_etapas_grupo.es_orden(viaje):   # an ordered trip starts its next stage at once
        return False
    viaje = viaje_de(db, grupo_id, bloquear=True)   # only now the row is locked; a second request sees the route already open
    if viaje.ruta is not None:
        return False
    d = _Datos(db, viaje, grupo_id, hoy, miembros=True)
    if not d.tramos or not d.tramos[-1].terminado:
        return False
    caminar = version_de(d.tramos[-1].ruta) == "caminar"
    anterior = (ruta_de(viaje.pais, d.tramos[-1].ruta), ruta_de(viaje.pais, d.tramos[-1].ruta, "en"))
    hechas = _terminadas(d.tramos, "ida") | _terminadas(d.tramos, "regreso")
    ritmos = [v.ritmo_semanal(d.acts.get(u.id, []), hoy) for m, u in d.miembros if not m.pausado]
    ritmo = v.ritmo_de_grupo(ritmos)   # same scale as the recommendation
    ultimos = {t.usuario_id: t for t in d.tramos if t.usuario_id is not None}   # each member's last tramo: what they walked since is carried in
    # the same arithmetic as the tramos `elegir` will open: the last tramo's discount plus what it fixed (`siguiente_tramo`), and only km from
    # this week on (what is left after an arrival counts from the current Monday)
    desde_lunes = lunes(hoy)
    traido = sum(km for u, t in ultimos.items()
                 for f, km in v.eventos_netos(v.sin_previo(d.acts.get(u, []), t.desde, t.previo_km), t.desde, d.gastado(t) + (t.km_fijo or 0.0))
                 if f >= desde_lunes)
    abiertos = viaje_niveles.abiertos(db, grupo_id=grupo_id)   # only a level the group has open can start by itself
    pais, ruta = proxima_ruta(viaje.pais, lambda p: viaje_niveles.solo_abiertas(_rutas_del_pais(p, "es", caminar, max(1, len(d.miembros))), abiertos),
                              hechas, ritmo, traido, corta=True, ritmo_real=sum(ritmos))
    try:
        elegir(db, grupo_id, pais, ruta, hoy)
    except ValueError:
        db.rollback()
        return False
    viaje = viaje_de(db, grupo_id)
    for t in db.scalars(select(ViajeTramo).where(ViajeTramo.viaje_id == viaje.id, ViajeTramo.cerrado.is_(False))):
        t.auto_inicio = True
    desde = {"nombre": anterior[0]["nombre"], "nombre_en": (anterior[1] or anterior[0])["nombre"]} if anterior[0] is not None else None
    _linea_ruta(db, grupo_id, None, pais, ruta, "ida", desde)
    db.commit()
    return True


def _linea_ruta(db: Session, gid: int, usuario_id: int | None, pais: str, ruta_id: str, sentido: str, desde: dict | None = None) -> None:
    """The ONE chat line when the group gets a route (`usuario_id` None = nobody chose: auto-started). The key carries the id of the last tramo,
    so choosing the same route again (nothing changed) writes nothing, and a later change to another route writes its own line."""
    from . import chat   # here: `chat` imports `avisos`, which imports this module
    viaje = viaje_de(db, gid)
    if viaje is None or viaje.ruta != ruta_id:
        return   # nothing was started (e.g. the arrival came first)
    ultimo = db.scalar(select(func.max(ViajeTramo.id)).where(ViajeTramo.viaje_id == viaje.id))
    es, en = ruta_de(pais, ruta_id), ruta_de(pais, ruta_id, "en")
    if es is not None:
        chat.linea_de_ruta(db, gid, usuario_id, es, {"nombre": (en or es)["nombre_en"] or (en or es)["nombre"]}, f"ruta:{gid}:{viaje.id}:{ultimo}", desde)


def _tras_llegar(db: Session, d: "_Datos", activos: list[int]) -> dict[int, ViajeTramo]:
    """After an arrival (not after abandoning) each active member's last tramo, so the next route inherits what they walked since, like the
    leftovers of a personal trip (`viaje_estado._abrir`). Loads their activities, which `_Datos` skips while no tramo is open. Only tramos
    the arrival closed (`terminado`) carry over."""
    ultimos: dict[int, ViajeTramo] = {}
    for t in d.tramos:   # in id order: the last one of each person wins
        if t.usuario_id in activos and t.terminado:
            ultimos[t.usuario_id] = t
    if ultimos:
        d.acts.update(viaje_km.de_personas(db, list(ultimos), min(t.desde for t in ultimos.values())))
    return ultimos


def abandonar(db: Session, grupo_id: int, ruta_id: str, hoy: date) -> None:
    """Deja la ruta en curso y el viaje del grupo queda sin ruta: se fijan los km de cada tramo, sin sellos ni llegada. Antes se revisa la
    llegada (si ya habían llegado, cuenta como llegada). Idempotente: solo actúa si `ruta_id` sigue siendo la ruta en curso."""
    viaje = viaje_de(db, grupo_id, bloquear=True)
    if viaje is None:
        return
    revisar(db, grupo_id, hoy, commit=False)
    if viaje.ruta is None or viaje.ruta != ruta_id or viaje_etapas_grupo.es_orden(viaje):   # an ordered trip is left by choosing another stage or trip
        return
    d = _Datos(db, viaje, grupo_id)
    for t in d.tramos:
        if not t.cerrado:
            t.km_fijo = round(d.km_vivo(t), 3)
            t.cerrado = True
    viaje.ruta = viaje.sentido = None
    viaje.abandonado = True
    db.flush()
    _lugares(db, viaje, d)


# --- lo que se ve ---------------------------------------------------------------------------------------------------------------

def _vuelta_terminada(pais: str, tramos: list[ViajeTramo], ruta: dict, sentido: str) -> list[ViajeTramo]:
    """Los tramos de la última vuelta terminada de esa ruta en ese sentido (las vueltas se separan donde los km fijos suman la ruta, con el
    largo que tenía el viaje de cada tramo)."""
    vueltas, actual_, acum = [], [], 0.0
    for t in (t for t in tramos if t.ruta == ruta["id"] and sentido_de(t) == sentido and t.terminado):
        actual_.append(t)
        acum += t.km_fijo or 0.0
        if acum >= _largo(pais, t) - 0.01:
            vueltas.append(actual_)
            actual_, acum = [], 0.0
    return vueltas[-1] if vueltas else actual_


def colores_de(con_tramo, activos) -> dict[int, int]:
    """{id: color 1-12}, estable: primero por orden del primer tramo de cada persona (`con_tramo`, ids en orden de tramo; admite None) y
    luego quienes no tienen tramo (llegaron mientras no había ruta, o el grupo no tiene viaje), en el orden de `activos` (membresía)."""
    color: dict[int, int] = {}
    for uid in (*con_tramo, *activos):
        if uid is not None and uid not in color:
            color[uid] = len(color) % COLORES + 1
    return color


def tramos_de_grupos(db: Session, grupo_ids) -> dict[int, list[int | None]]:
    """{grupo_id: ids de persona de sus tramos, en orden} de varios grupos con una consulta; sin viaje o sin tramos, el grupo no sale."""
    salida: dict[int, list[int | None]] = {}
    for gid, uid in db.execute(select(Viaje.grupo_id, ViajeTramo.usuario_id).join(ViajeTramo, ViajeTramo.viaje_id == Viaje.id)
                               .where(Viaje.grupo_id.in_(list(grupo_ids))).order_by(ViajeTramo.id)):
        salida.setdefault(gid, []).append(uid)
    return salida


def _colores(d: _Datos) -> tuple[dict, dict[int, int]]:
    """({id: usuario} de quienes siguen en el grupo sin pausar, {id: color 1-12} de `colores_de`)."""
    activos = {u.id: u for m, u in d.miembros if not m.pausado}
    return activos, colores_de((t.usuario_id for t in d.tramos), activos)


def _personas(d: _Datos, tramos: list[ViajeTramo], ruta_km: float, yo: int, total_km: float, total_pct: float):
    """(personas, otros, peloton) sin ranking. Con nombre, color y corredor solo quien sigue en el grupo y no está pausado; el resto, junto,
    en gris."""
    activos, color = _colores(d)
    visibles = {k: u for k, u in activos.items() if k not in d.ocultos}   # a blocked person goes gray with the others: the group total stays whole
    filas_t = [{"usuario_id": t.usuario_id, "nombre": grupos.nombre_de(activos[t.usuario_id]) if t.usuario_id in visibles else None,
                "km": d.km_vivo(t), "cerrado": t.usuario_id not in visibles} for t in tramos]
    con_tramo = {t.usuario_id for t in tramos}
    filas_t += [{"usuario_id": uid, "nombre": grupos.nombre_de(u), "km": 0.0, "cerrado": False} for uid, u in visibles.items() if uid not in con_tramo]
    filas = v.reparto(filas_t, ruta_km)   # quien sigue en el grupo sale siempre, aunque aún no tenga km en esta ruta
    nombrados = [f for f in filas if not f["gris"]]
    grises = [f for f in filas if f["gris"]]
    otros_bruto = sum(f["bruto"] for f in grises)
    brutos = [f["bruto"] for f in nombrados] + [otros_bruto]
    kms = v.redondear_reparto(brutos, total_km)
    pcts = v.redondear_reparto([min(100.0, b / ruta_km * 100) if ruta_km else 0.0 for b in brutos], total_pct)
    cuenta: dict[str, int] = {}
    personas = []
    for i, f in enumerate(nombrados):
        n = cuenta[f["nombre"]] = cuenta.get(f["nombre"], 0) + 1
        personas.append({"nombre": f["nombre"] if n == 1 else f"{f['nombre']} ({n})", "color": color[f["usuario_id"]], "km": kms[i],
                         "pct": pcts[i], "yo": f["usuario_id"] == yo, "foto": d.fotos.get(f["usuario_id"])})
    salen, pueden = v.peloton([{"color": color[f["usuario_id"]], "foto": d.fotos.get(f["usuario_id"]), "reloj": f["usuario_id"] in d.relojes, "km": f["bruto"],
                                "yo": f["usuario_id"] == yo, "viste": d.viste.get(f["usuario_id"]), "mascota": d.mascotas.get(f["usuario_id"])} for f in nombrados], EN_ESCENAS, EN_MAPA)
    por_km = sorted(range(len(personas)), key=lambda i: (-personas[i]["km"], i))   # the ranking the list paints: most km first, ties alphabetical
    for puesto, i in enumerate(por_km, 1):
        personas[i]["puesto"] = puesto
    corredores = [{"color": q["color"], "foto": q["foto"], "reloj": q["reloj"], "mapa": q["mapa"], "yo": q["yo"], **({"viste": q["viste"]} if q["viste"] else {}),
                   **({"mascota": q["mascota"]} if q["mascota"] else {})} for q in salen]
    peloton = {"corredores": corredores, "mas_mapa": pueden - sum(q["mapa"] for q in corredores), "mas": pueden - len(corredores)}
    return personas, {"km": kms[-1], "pct": pcts[-1]}, peloton


def puede_elegir(admin: bool, viaje: Viaje | None, auto: bool = False) -> bool:
    """Who picks the route: the admin always (start, change, abandon); any member while the group has no active route (never chosen,
    arrived or abandoned), so the group is not stuck waiting for the admin; and any member while the route was started by the system
    (`auto`: within `AUTO_CAMBIO_DIAS`), because nobody chose it."""
    return admin or auto or viaje is None or viaje.ruta is None


def cambio_auto(db: Session, viaje: Viaje | None, hoy: date) -> bool:
    """True while the group's route in progress was started by the system and may still be changed by anyone without losing km."""
    if viaje is None or viaje.ruta is None:
        return False
    abiertos = db.scalars(select(ViajeTramo).where(ViajeTramo.viaje_id == viaje.id, ViajeTramo.cerrado.is_(False)))
    return any(auto_cambiable(t, hoy) for t in abiertos)


def resumen(db: Session, grupo_id: int, admin: bool, idioma: str = "es") -> dict | None:
    """Lo mínimo para la tarjeta de la página del grupo: {estado, ruta: nombre|None, sentido}. En el regreso, `ruta` es el lugar al que se
    regresa. Una consulta (dos al llegar, para el nombre). Sin viaje todos los miembros ven la invitación a empezarlo (cualquiera puede).
    No cuenta km ni revisa la llegada."""
    viaje = viaje_de(db, grupo_id)
    if viaje is None:
        return {"estado": "sin_empezar", "ruta": None, "sentido": "ida"}
    if viaje.ruta:
        estado, ruta_id, sentido = "en_camino", viaje.ruta, sentido_de(viaje)
    elif viaje.abandonado:
        return {"estado": "sin_ruta", "ruta": None, "sentido": "ida"}
    else:
        ult = db.execute(select(ViajeTramo.ruta, ViajeTramo.sentido).where(ViajeTramo.viaje_id == viaje.id)
                         .order_by(ViajeTramo.id.desc()).limit(1)).first()
        estado, ruta_id, sentido = "llego", ult.ruta if ult else None, (ult.sentido if ult else None) or "ida"
    r = ruta_de(viaje.pais, ruta_id, idioma)
    if r and sentido == "regreso":
        r = _lado(datos_viaje.cargar(viaje.pais, idioma), r, sentido)[1]
    return {"estado": estado, "ruta": r["nombre"] if r else None, "sentido": sentido}


def _viste_de(db: Session, d: "_Datos", zona: str | None) -> None:
    """Llena `d.viste` y `d.mascotas` con lo que lleva y la mascota que eligió cada miembro sin pausar en `zona` (una sola consulta para todo el grupo; sin zona, nada)."""
    uids = [u.id for m, u in d.miembros if not m.pausado]
    d.viste = vestuario.de_varias(db, uids, zona)
    d.mascotas = premios.mascotas_de(db, uids, zona)


def monitos(db: Session, grupo_id: int, yo: int, hoy: date, semana: dict | None = None) -> list[dict]:
    """Los monitos grandes de la página del grupo (`GET /api/grupos/<id>` › `monitos`), todos (hasta `COLORES`), cada uno con su
    `turno` según `v.peloton` (tú, más km, con foto, alfabético; el JS pinta los que quepan). Con viaje en camino cuentan los km de la vuelta en curso; si no, los de
    esta semana (correr y caminar). Solo miembros sin pausa; quien mira en pausa sale solo. En orden alfabético, sin km.
    `semana` ({uid: {km, ses, orden}}, de `grupos_resumen.semana_monitos`): suma esas tres claves a cada uno.
    Cada uno trae `mascota` (id, la que eligió en la zona del viaje) y `baile` {zona, nivel} (el que elige o su más alto ganado) solo si los tiene.
    -> [{nombre (el de pila), foto, color, yo, turno, viste?, mascota?, baile?, km?, ses?, orden?}]"""
    viaje = viaje_de(db, grupo_id)
    d = _Datos(db, viaje, grupo_id, miembros=True, viewer=yo)
    activos = {u.id: u for m, u in d.miembros if not m.pausado and u.id not in d.ocultos}
    if yo not in activos:
        activos = {u.id: u for m, u in d.miembros if u.id == yo}
    if viaje is not None and viaje.ruta:
        km: dict[int, float] = {}
        for t in _de_la_ruta(d.tramos, viaje.ruta, sentido_de(viaje)):
            if t.usuario_id in activos:
                km[t.usuario_id] = km.get(t.usuario_id, 0.0) + d.km_vivo(t)
    else:
        km = {u: sum(k for _, k in acts) for u, acts in viaje_km.de_personas(db, set(activos), lunes(hoy)).items()}
    color = (colores_de((t.usuario_id for t in d.tramos), [*(u.id for m, u in d.miembros if not m.pausado), yo]) if d.tramos
             else colores_de((), [u.id for _, u in d.miembros]))
    nombre = lambda u: (grupos.nombre_de(activos[u]).casefold(), u)   # noqa: E731
    fotos = perfil.urls_foto(db, list(activos))   # una sola consulta, antes de elegir: la foto desempata
    relojes = tubo.con_reloj(db, list(activos))
    zona = viaje.pais if viaje is not None and (viaje.ruta or not viaje.abandonado) else None   # grupo sin ruta: sin nada; quien mira en pausa, sin nada
    if zona is not None:
        premios.estrenar(db, list(activos), hoy)   # members who never had their silent first revision get it now (else: no dance shown)
    _viste_de(db, d, zona)
    bailes = premios.bailes_de(db, list(activos), zona)
    filas = [{"uid": u, "km": km.get(u, 0.0), "yo": u == yo, "foto": fotos.get(u)} for u in sorted(activos, key=nombre)]
    salen, _ = v.peloton(filas, COLORES, COLORES)
    return [{"nombre": (activos[f["uid"]].nombre or grupos.nombre_de(activos[f["uid"]])).split()[0], "foto": f["foto"], "reloj": f["uid"] in relojes,
             "color": color[f["uid"]], "yo": f["yo"], "turno": f["turno"], **({"viste": d.viste[f["uid"]]} if f["uid"] in d.viste else {}),
             **({"mascota": d.mascotas[f["uid"]]} if f["uid"] in d.mascotas else {}), **({"baile": {"zona": zona, "nivel": bailes[f["uid"]]}} if f["uid"] in bailes else {}),
             **((semana or {}).get(f["uid"], {}))} for f in salen]


def _corredores_hoy(d: _Datos, tramos: list[ViajeTramo], yo: int) -> list[dict]:
    """Las cabecitas de la tarjeta de Hoy: todas las de quien sigue en el grupo sin pausar (hasta `COLORES`), con su `turno`
    según `v.peloton` (el JS pinta las que quepan). Salen la propia primero y los demás en orden alfabético. -> [{foto, reloj, color, turno, viste?, mascota?}]"""
    activos, color = _colores(d)
    activos = {k: u for k, u in activos.items() if k not in d.ocultos}
    km: dict[int, float] = {}
    for t in tramos:
        if t.usuario_id in activos:
            km[t.usuario_id] = km.get(t.usuario_id, 0.0) + d.km_vivo(t)
    nombre = lambda u: (grupos.nombre_de(activos[u]).casefold(), u)   # noqa: E731
    filas = [{"uid": u, "km": km.get(u, 0.0), "yo": u == yo, "foto": d.fotos.get(u)} for u in sorted(activos, key=nombre)]
    salen, _ = v.peloton(filas, COLORES, COLORES)
    salen.sort(key=lambda f: not f["yo"])   # estable: la propia primero, los demás alfabético
    return [{"foto": f["foto"], "reloj": f["uid"] in d.relojes, "color": color[f["uid"]], "turno": f["turno"],
             **({"viste": d.viste[f["uid"]]} if f["uid"] in d.viste else {}), **({"mascota": d.mascotas[f["uid"]]} if f["uid"] in d.mascotas else {})} for f in salen]


def _km_antes(d: _Datos, tramos: list[ViajeTramo], km: float) -> float | None:
    """Los km de la tarjeta antes de lo último que se sumó (el día más reciente con km nuevos de las personas del grupo): para repetir la
    carrera de los monitos en Hoy y Viajes. Solo un número (sin fechas). None si no hay nada que repetir."""
    por_dia: dict = {}
    for t in tramos:
        if t.cerrado or t.km_fijo is not None:
            continue
        for f, k in v.eventos_netos(d.suyas(t), t.desde, d.descuento(t)):
            por_dia[f] = por_dia.get(f, 0.0) + k
    if not por_dia:
        return None
    ultimo = por_dia[max(por_dia)]
    return round(max(0.0, km - ultimo), 3) if ultimo > 0.0 and km > 0.0 else None



def _joined_late(tramos, uid: int) -> bool:
    """True when this person's first tramo of the route was created after the trip began (its first tramos are created together)."""
    own = [t.creado for t in tramos if t.usuario_id == uid and t.creado is not None]
    start = min((t.creado for t in tramos if t.creado is not None), default=None)
    return bool(own and start and min(own) > start + timedelta(minutes=1))


def _tarjeta_hoy(db: Session, grupo_id: int, yo: int, hoy: date, idioma: str, pendientes: list | None = None) -> dict | None:
    """La tarjeta de Hoy de un grupo (sin su id ni su nombre) o None si no hay nada que mostrar. Revisa la llegada y hace commit."""
    viaje = viaje_de(db, grupo_id)
    if viaje is not None and viaje_etapas_grupo.es_orden(viaje):   # the card of the piece the ordered trip is in (only with the switch on)
        return _tarjeta_hoy_orden(db, grupo_id, viaje, yo, hoy, idioma)
    if viaje is None:
        return None
    if auto_iniciar(db, grupo_id, hoy):
        viaje = viaje_de(db, grupo_id)
    d = _Datos(db, viaje, grupo_id, miembros=True, viewer=yo)
    _revisar(db, viaje, d, hoy)
    _lugares(db, viaje, d)
    db.commit()
    llego = viaje.ruta is None
    if llego:
        if viaje.abandonado or not d.tramos:
            return None
        ruta_id, sentido = d.tramos[-1].ruta, sentido_de(d.tramos[-1])
        fecha = viaje.llegada or db.scalar(select(func.max(Sello.fecha)).where(Sello.clave == f"g{grupo_id}", Sello.ruta == ruta_id))
        if fecha is None or fecha < hoy - timedelta(days=DIAS_LLEGO):
            return None
    else:
        ruta_id, sentido = viaje.ruta, sentido_de(viaje)
    ruta = ruta_de(viaje.pais, ruta_id, idioma)
    if ruta is None:
        return None
    pais = datos_viaje.cargar(viaje.pais, idioma)
    tramos = _vuelta_terminada(viaje.pais, d.tramos, ruta, sentido) if llego else _de_la_ruta(d.tramos, ruta_id, sentido)
    if tramos:
        ruta = viaje_largo.de_tramo(viaje.pais, tramos[-1], True, idioma) or ruta   # with the length this trip started with
    d.fotos = perfil.urls_foto(db, [u.id for m, u in d.miembros if not m.pausado])
    d.relojes = tubo.con_reloj(db, [u.id for m, u in d.miembros if not m.pausado])
    _viste_de(db, d, viaje.pais)
    km = None if llego else sum(d.km_vivo(t) for t in tramos)
    antes = None if km is None else _km_antes(d, tramos, km)
    mi_km = round(sum(d.km_vivo(t) for t in tramos if t.usuario_id == yo), 1)   # «Tu parte»: what the viewer put into this route
    mi_tope = llego and mi_km > 0 and _recortado(db, yo, tramos, fecha) - mi_km > 0.05   # arrival card: was the activity that crossed the line trimmed?
    auto = not llego and any(t.auto_inicio and t.abierto is not None and (hoy - t.abierto).days <= AUTO_AVISO_DIAS for t in tramos)
    # «Tu parte» includes km done while the group had no route: said only during the first days of the route (after that it is just part of the km)
    incluye = round(sum(t.traido_km or 0.0 for t in tramos if t.usuario_id == yo and t.abierto is not None
                        and (hoy - t.abierto).days <= DIAS_INCLUYE), 1)
    # «Cuenta desde que entraste al grupo» only for who joined after the trip began (its first tramos are created together)
    tarde = _joined_late(tramos, yo)
    mi_desde = min((t.desde for t in tramos if t.usuario_id == yo), default=None) if tarde and not llego else None   # the day their km start counting
    trae = None if llego else trae_de(tramos, hoy, dias=1)   # members live in different time zones: a day of margin
    tarjeta = vista_hoy(pais, ruta, sentido, viaje.pais, km, idioma, pendientes)
    if not llego and tarjeta.get("falta"):   # the next stop is the place the group just reached: «pass again», not «10 km to go»
        previos = [t for t in d.tramos if t.cerrado and (t.ruta, sentido_de(t)) != (ruta_id, sentido)]
        previa = viaje_largo.de_tramo(viaje.pais, previos[-1], True, idioma) if previos else None
        hechos = sum(t.km_fijo or 0.0 for t in previos if (t.ruta, sentido_de(t)) == (previos[-1].ruta, sentido_de(previos[-1])))   # everyone's share
        if previa is not None and previa["nombre"] == tarjeta["falta"]["lugar"] and hechos >= previa["km"] - 0.05:
            tarjeta["falta"]["repite"] = True
    return {"estado": "llego" if llego else "en_camino", **tarjeta, "corredores": _corredores_hoy(d, tramos, yo),
            **({} if antes is None else {"km_antes": antes}), **({"mi_km": mi_km} if mi_km > 0 else {}), **({"mi_incluye": incluye} if mi_km > 0 and incluye > 0 else {}), **({"mi_tarde": True} if mi_km > 0 and tarde else {}), **({"mi_tope": True} if mi_tope else {}), **({"mi_desde": mi_desde.isoformat()} if mi_desde else {}),
            **({"trae": trae} if trae else {}), **({"auto": True} if auto else {}),
            **({"cambio": True} if any(auto_cambiable(t, hoy) for t in tramos) else {}), **_cambiar_semana_hoy(db, grupo_id, d, tramos, llego, hoy, yo)}


def _tarjeta_hoy_orden(db: Session, grupo_id: int, viaje: Viaje, yo: int, hoy: date, idioma: str) -> dict | None:
    """The Hoy card of a group on an ordered trip: the card of its piece (`viaje_etapas._hoy`) and the faces of whoever runs. Checks the arrival first."""
    if not viaje_etapas_grupo.tiene(db.get(Grupo, grupo_id)):
        return None
    _revisar(db, viaje, _Datos(db, viaje, grupo_id, miembros=True, viewer=yo), hoy)
    db.commit()
    viaje = viaje_de(db, grupo_id)
    if viaje is None or viaje.ruta is None or not viaje_etapas_grupo.es_orden(viaje):
        return None
    d = _Datos(db, viaje, grupo_id, miembros=True, viewer=yo)
    tarjeta = viaje_etapas_grupo.estado(db, viaje, d, db.get(Usuario, yo), False, hoy, idioma, (viaje.pais,))["viajes"][0]["hoy"]
    if tarjeta is None:
        return None
    d.fotos = perfil.urls_foto(db, [u.id for m, u in d.miembros if not m.pausado])
    d.relojes = tubo.con_reloj(db, [u.id for m, u in d.miembros if not m.pausado])
    _viste_de(db, d, viaje.pais if viaje.pais in datos_viaje.PAISES else None)   # an ordered trip has no wardrobe yet (B4)
    return {**tarjeta, "corredores": _corredores_hoy(d, [t for t in d.tramos if not t.cerrado], yo)}


def _recortado(db: Session, uid: int, tramos: list[ViajeTramo], llegada: date) -> float:
    """What `uid` did on this route up to the arrival day, before the activity that crossed the finish line was trimmed (`_revisar`)."""
    suyos = [t for t in tramos if t.usuario_id == uid]
    if not suyos:
        return 0.0
    acts = viaje_km.de_personas(db, [uid], min(t.desde for t in suyos)).get(uid, [])
    total = 0.0
    for t in suyos:
        hechas = v.sin_previo(acts, t.desde, t.previo_km)
        total += v.km_tramo([a for a in hechas if a[0] <= llegada], t.desde, viaje_km.descuento_de(t, hechas))
    return total


def para_hoy(db: Session, usuario, hoy: date, idioma: str = "es", pendientes: list | None = None) -> list[dict]:
    """Lo que Hoy sabe de los viajes de grupo (`ui.viajes_grupo`): una tarjeta por cada grupo de la persona (donde no esté en pausa) con
    viaje en curso o recién llegado, ordenadas por nombre de grupo. Abrirla revisa la llegada (`_revisar`, idempotente): los sellos salen al
    abrir Hoy. En el regreso, `ruta` es el lugar al que se regresa y `lugares` van en ese orden.
    Lista blanca exacta y sin fechas: en_camino {estado, grupo_id, grupo, ruta_id, ruta, sentido, km, total, lugares, corredores, zona, pct,
    falta: {lugar, km}, paso? {cosa, nombre, dato}, km_antes? (los km antes de lo último que se sumó, para repetir la carrera)} (el globito de quien mira; cada corredor trae su `viste`) | llego (lo mismo sin pct, falta ni paso, con km = total; hasta `DIAS_LLEGO` días tras la última llegada, `viajes.llegada`; sin ella, la fecha del sello del grupo).
    `paso.nuevo`: como en `viaje_estado.para_hoy` (`pendientes` compartida, o aquí con una sola consulta para todos los grupos).
    Un grupo que truena se omite y se registra: Hoy nunca se cae por el viaje."""
    yo = usuario.id
    propios = pendientes is None
    pendientes = [] if propios else pendientes
    try:
        suyos = db.execute(select(Grupo.id, Grupo.nombre).join(MiembroGrupo, MiembroGrupo.grupo_id == Grupo.id)
                           .join(Viaje, Viaje.grupo_id == Grupo.id)
                           .where(MiembroGrupo.usuario_id == yo, MiembroGrupo.pausado.is_(False))).all()
    except Exception:   # noqa: BLE001 - Hoy no depende del viaje
        log.exception("ui.viajes_grupo de usuario %s", yo)
        db.rollback()
        return []
    salida = []
    for gid, nombre in sorted(suyos, key=lambda g: (g[1].casefold(), g[0])):
        try:
            tarjeta = _tarjeta_hoy(db, gid, yo, hoy, idioma, pendientes)
        except Exception:   # noqa: BLE001 - un grupo que truena no esconde los demás
            log.exception("ui.viajes_grupo del grupo %s", gid)
            db.rollback()
            continue
        if tarjeta is not None:
            salida.append({"grupo_id": gid, "grupo": nombre, **tarjeta})
    if propios:
        marcar_nuevos(db, yo, hoy, pendientes)
    return salida


def armar(db: Session, request: Request, usuario, grupo: Grupo, admin: bool, pais_id: str | None = None) -> dict:
    """El estado del viaje del grupo, para quien lo mira (revisa la llegada primero). Es lo único que sale por la API. `pais_id` (`?pais=`, lista
    blanca) solo cambia lo que se ve antes de empezar, sin ruta (`sin_ruta`, tras abandonar) o tras llegar (`previa`); con el viaje en camino
    manda el país del viaje, salvo que `?pais=` pida mirar (`previa` y `textos.mirando`: solo mirar, nada se guarda)."""
    hoy = hoy_de(request, db, usuario)
    idioma = request.state.idioma
    viaje = viaje_de(db, grupo.id)
    d = _Datos(db, viaje, grupo.id, hoy, miembros=True, viewer=usuario.id)
    if viaje is not None:
        _revisar(db, viaje, d, hoy)
        if auto_iniciar(db, grupo.id, hoy):
            viaje = viaje_de(db, grupo.id)
            d = _Datos(db, viaje, grupo.id, hoy, miembros=True, viewer=usuario.id)
        _lugares(db, viaje, d)
        db.commit()
    en_orden = {"orden": viaje_etapas_grupo.estado(db, viaje, d, usuario, admin, hoy, idioma)} if viaje_etapas_grupo.tiene(grupo) else {}
    if viaje_etapas_grupo.es_orden(viaje):   # the rest of the answer is the one of a group with no trip; the stages are in `orden`
        viaje, d.tramos = None, []
    cambio = cambio_auto(db, viaje, hoy)
    es_admin = admin
    admin = puede_elegir(admin, viaje, cambio)   # from here on «admin» means «may choose the route»: texts and `puede_elegir` follow it
    d.fotos = perfil.urls_foto(db, [u.id for m, u in d.miembros if not m.pausado])
    d.relojes = tubo.con_reloj(db, [u.id for m, u in d.miembros if not m.pausado])
    viaje_real = viaje
    pedido = pais_id if pais_id in datos_viaje.PAISES else None
    suelto = viaje_real is not None and viaje_real.ruta is None and bool(viaje_real.abandonado)
    mirando = viaje_real is not None and viaje_real.ruta is not None and pedido is not None   # en camino: solo mirar (cualquier país, también el propio)
    previa = mirando or (viaje_real is not None and viaje_real.ruta is None and not suelto and pedido is not None and pedido != viaje_real.pais)
    viaje = None if previa else viaje_real
    pais_id = pedido if pedido and (viaje is None or suelto) \
        else viaje_real.pais if viaje_real is not None else datos_viaje.PAISES[0]
    pais = datos_viaje.cargar(pais_id, idioma)
    ruta_ref = viaje_real.ruta if mirando else (viaje.ruta or (d.tramos[-1].ruta if d.tramos else None)) if viaje is not None else None
    # no route yet: the selector opens in the version the person who looks (and may choose) would use (walking for someone without a watch or who only walks)
    # looking at another country after an arrival: the group keeps the version of its last route (a walking family is not offered «Corriendo»)
    ruta_ref = ruta_ref or (d.tramos[-1].ruta if d.tramos else None)
    version = version_de(ruta_ref) if ruta_ref else viaje_km.version_sugerida(db, usuario.id, hoy)
    rutas = _rutas_del_pais(pais_id, idioma, version == "caminar", max(1, len(d.miembros)))   # what each would measure if started now
    activas = [d.acts.get(u.id, []) for m, u in d.miembros if not m.pausado]
    ritmo_texto = v.ritmo_para_texto(activas, hoy)   # the duration texts need a few active days behind them
    en_curso = viaje.ruta if viaje is not None else None
    avance, avance_r = ({r["id"]: sum(d.km_vivo(t) for t in _de_la_ruta(d.tramos, r["id"], s)) for r in rutas} for s in v.SENTIDOS)
    regresadas = _terminadas(d.tramos, "regreso")
    hechas = _terminadas(d.tramos, "ida") | regresadas
    idas_hechas = _terminadas(d.tramos, "ida") | _idas_selladas(db, grupo.id) if viaje_real is not None else set()
    de_regreso = {t.ruta for t in d.tramos if sentido_de(t) == "regreso"}
    empezadas = {t.ruta for t in d.tramos} | ({viaje_real.ruta} if viaje_real is not None and viaje_real.ruta else set())
    abiertos = viaje_niveles.abiertos(db, grupo_id=grupo.id)
    cerradas = viaje_niveles.motivos(lambda clave, **vars: _t(request, clave, **vars), rutas, abiertos, True)
    cortas = viaje_niveles.motivos(lambda clave, **vars: _t(request, clave, **vars), rutas, abiertos, True, corto=True)
    para_empezar = viaje_niveles.solo_abiertas(rutas, abiertos)   # the recommendation is always a route that can be started
    pendientes = [r for r in para_empezar if r["id"] not in hechas] or para_empezar
    ritmos = [v.ritmo_semanal(acts, hoy) for acts in activas]
    terminada = d.tramos[-1].ruta if viaje is not None and en_curso is None and not suelto and d.tramos else None
    estado = "sin_empezar" if viaje is None else "en_camino" if en_curso else "sin_ruta" if suelto else "llego"
    recomendada = recomendada_de_grupo(pendientes, v.ritmo_de_grupo(ritmos), sum(ritmos), estado == "llego")
    sentido = sentido_de(viaje) if en_curso else sentido_de(d.tramos[-1]) if terminada else "ida"
    _viste_de(db, d, pais_id if estado in ("en_camino", "llego") else None)   # lo que lleva cada quien en la zona que se mira; sin ruta, sin nada
    ruta = ruta_de(pais_id, en_curso or terminada, idioma) if viaje is not None else None
    tramos_ruta = ([] if ruta is None else _de_la_ruta(d.tramos, ruta["id"], sentido) if estado == "en_camino"
                   else _vuelta_terminada(pais_id, d.tramos, ruta, sentido))
    if tramos_ruta:
        ruta = viaje_largo.de_tramo(pais_id, tramos_ruta[-1], True, idioma) or ruta   # with the length this trip started with
    rutas = _rutas_vigentes(pais_id, d.tramos, rutas, idioma, ruta if estado == "llego" and tramos_ruta else None)
    gemelas_ = _rutas_vigentes(pais_id, d.tramos, _rutas_del_pais(pais_id, idioma, version != "caminar", max(1, len(d.miembros))), idioma)
    km = (min((avance_r if sentido == "regreso" else avance).get(en_curso, 0.0), ruta["km"]) if en_curso and ruta
          else ruta["km"] if ruta else 0.0)
    pv, rv = _lado(pais, ruta, sentido) if ruta else (pais, None)   # como se lee en el sentido en que van
    av = v.avance(rv, km) if ruta else None

    personas, otros, peloton = [], {"km": 0.0, "pct": 0.0}, None
    siguiente = {"nombre": av["siguiente"]["nombre"], "faltan": av["siguiente"]["km"] - km} if av and av["siguiente"] else None
    if ruta and av:
        personas, otros, peloton = _personas(d, tramos_ruta, ruta["km"], usuario.id, av["km"], av["pct"])
    llego = _t(request, "viaje.g_llego_admin" if admin else "viaje.g_llego_miembro")
    if estado == "llego":   # every route of the zone done: name the next zone and its first route (the picker marks none here)
        zona = texto_zona_terminada(
            request, pais_id, pais, lambda p: viaje_niveles.solo_abiertas(_rutas_del_pais(p, idioma, version == "caminar", max(1, len(d.miembros))), abiertos),
            hechas, True)
        llego = zona or llego   # the zone text already says to pick the next route (anyone in the group may: no active route), so no second «Escoge…»
        largo = texto_algo_mas_largo(
            request, pais_id, lambda p: viaje_niveles.solo_abiertas(_rutas_del_pais(p, idioma, version == "caminar", max(1, len(d.miembros))), abiertos),
            hechas, pendientes, recomendada, ruta, sum(ritmos), True)
        llego = f"{llego} {largo}" if largo else llego
    textos = textos_viaje(request, pais=pais, ruta=ruta, pv=pv, rv=rv, av=av, estado=estado, sentido=sentido, ritmo=ritmo_texto, siguiente=siguiente,
                          previa=previa, mirando=mirando, g=True, ritmo_llego=llego, ritmo_previa=llego,
                          ritmo_empezar=_t(request, "viaje.g_empezar_admin" if admin else "viaje.g_empezar_miembro"), cambio=cambio)
    avisos = []
    if estado == "en_camino":   # «The trip starts with 6.2 km» (only what came in when the lap began, only its first days) and, before the first stop, that it can grow
        trae_semana = sum(t.traido_km or 0.0 for t in tramos_ruta if t.abierto is not None and (hoy - t.abierto).days <= DIAS_INCLUYE)
        if trae_semana >= 0.05:
            avisos.append(_t(request, "viaje.g_arranca", km=_num(round(trae_semana, 1))))
        primera = rv["paradas"][0] if rv and rv["paradas"] else None
        crece = (tramos_ruta and tramos_ruta[-1].km_ruta is not None and primera is not None and km < primera["km"] - 1e-9
                 and datos_viaje.ruta_de(pais_id, en_curso, grupo=True) is not None)
        if crece:
            avisos.append(_t(request, "viaje.g_crece", km=_num(rv["km"]), lugar=primera["nombre"]))
    if avisos:
        textos["arranca"] = " ".join(avisos)

    def personas_de(r: dict, s: str, base: dict, propia: bool) -> dict:
        if propia:
            return {"personas": personas, "otros": otros, "peloton": peloton}
        suyos = _de_la_ruta(d.tramos, r["id"], s) if viaje is not None else []
        quienes, resto, corren = _personas(d, suyos, r["km"], usuario.id, base["km"], base["pct"])
        if viaje is None:   # sin viaje no hay reparto, pero en la salida ya se ve quiénes irían
            quienes, resto = [], {"km": 0.0, "pct": 0.0}
        return {"personas": quienes, "otros": resto, "peloton": corren}

    previa_rutas = {r["id"]: p for r in rutas if r["id"] != viaje_real.ruta and (p := previa_cambio(db, grupo.id, pais_id, r["id"], hoy)) is not None} \
        if (cambio or estado == "llego") and viaje_real is not None and pais_id == viaje_real.pais else {}
    filas = filas_viaje(request, pais=pais, rutas=rutas, ruta=ruta, av=av, sentido=sentido, textos=textos, estado=estado, ritmo=ritmo_texto,
                        guardado=avance, guardado_r=avance_r, previa_cambio=previa_rutas, hechas=hechas, regresadas=regresadas, recomendada=recomendada, en_curso=en_curso,
                        abre_de=lambda r: puede_regreso(pais_id, r, idas_hechas), escenas_en=empezadas, de_regreso=de_regreso, g=True,
                        extra=personas_de, otras={r["id"]: r for r in gemelas_}, cerradas=cerradas, cerradas_cortas=cortas)
    return {**respuesta_viaje(pais_id=pais_id, pais=pais, idioma=idioma, estado=estado, previa=previa, ruta=ruta, rv=rv, av=av, sentido=sentido,
                              textos=textos, filas=filas, hoy=hoy, version=version,
                              ya_llego=viaje_etapas_grupo.tiene(grupo) or viaje_etapas.tiene(usuario)   # switch on: every trip, the same list everywhere
                              or db.scalar(select(Sello.id).where(Sello.usuario_id == usuario.id, Sello.pais.in_(datos_viaje.PAISES)).limit(1)) is not None
                              or bool(_idas_selladas(db, grupo.id))),
            **({"cambio": True} if cambio and (viaje_real is None or pais_id == viaje_real.pais) else {}),   # another country: no change button (only on arrival)
            "es_admin": es_admin, "puede_elegir": admin, "n_personas": sum(1 for m, _ in d.miembros if not m.pausado),
            **({"cambiar_semana": True} if _cambio_visible(d.tramos, estado, cambio, previa, hoy) else {}),
            **({"admin_nombre": _quien_administra(db, grupo.id, d.miembros, usuario.id)[1]} if not es_admin and d.miembros else {}),
            **({"mi_tarde": True} if _joined_late(tramos_ruta, usuario.id) else {}), "personas": personas, "otros": otros, "pasaporte": _pasaporte_de(db, request, usuario, hoy),
            **en_orden}


def _cambiar_semana_hoy(db: Session, grupo_id: int, d: "_Datos", tramos: list, llego: bool, hoy: date, yo: int) -> dict:
    """The Hoy card of a route the group CHOSE, in its first week: who may change it gets «Cambiar de ruta» and the rest the line saying who
    to ask (same rule as the trip page, `_cambio_visible`)."""
    if llego or not _cambio_visible(tramos, "en_camino", False, False, hoy) or any(auto_cambiable(t, hoy) for t in tramos):
        return {}
    es_admin, nombre = _quien_administra(db, grupo_id, d.miembros, yo)
    return {"cambiar_semana": True, **({"es_admin": True} if es_admin else {}), **({"admin_nombre": nombre} if nombre and not es_admin else {})}


def _quien_administra(db: Session, grupo_id: int, miembros: list, yo: int) -> tuple[bool, str | None]:
    """(does the viewer administer the group, the name of an admin who is not the viewer). The name is for «Pídeselo a {nombre}»."""
    grupo = db.get(Grupo, grupo_id)
    admins = [u for m, u in miembros if grupo is not None and grupos.admin_de(grupo, m)]
    return any(u.id == yo for u in admins), next((grupos.nombre_de(u) for u in admins if u.id != yo), None)


def _cambio_visible(tramos: list, estado: str, cambio: bool, previa: bool, hoy: date) -> bool:
    """True during the first `AUTO_CAMBIO_DIAS` days of a route the group CHOSE (the system-started one has its own change mode, `cambio`): the
    card then shows a visible «Cambiar de ruta» for who may change it (the ⋯ menu action, `es_admin`) and a line saying who can for the rest."""
    return (estado == "en_camino" and not cambio and not previa
            and any(not t.cerrado and t.abierto is not None and (hoy - t.abierto).days <= AUTO_CAMBIO_DIAS for t in tramos))


def _pasaporte_de(db: Session, request: Request, usuario, hoy: date) -> dict:
    """El pasaporte personal de quien mira (el mismo de `/api/viaje`); nunca el de otro miembro."""
    mio = viaje_personal(db, usuario)
    return pasaporte(db, request, usuario, hoy=hoy, inscritas=rutas_inscritas(db, mio), de_regreso=rutas_inscritas(db, mio, "regreso"))


@router.get("/api/grupos/{gid}/viaje")
def ver(gid: int, request: Request, pais: str | None = None, usuario=Depends(actual), db=Depends(get_db)):
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401, headers=_SIN_CACHE)
    p = grupos.propio(None, usuario, db, gid)
    if p is None:
        return JSONResponse({"error": "No encontrado."}, status_code=404, headers=_SIN_CACHE)
    return JSONResponse(armar(db, request, usuario, p[0], grupos.admin_de(p[0], p[1]), pais), headers=_SIN_CACHE)


@router.post("/api/grupos/{gid}/viaje/elegir")
def elegir_ruta(gid: int, request: Request, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    """Inicia, cambia de ruta o empieza la siguiente, en `sentido` «ida» (si no viene) o «regreso». Con una ruta en curso solo el admin;
    sin ruta activa (sin empezar, tras llegar o tras abandonar) cualquier miembro (`puede_elegir`). 403 si no puede, 404 si no es del grupo, 400 si el país, la ruta o el sentido no existen, o si el regreso aún no está abierto."""
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401, headers=_SIN_CACHE)
    p = grupos.propio(None, usuario, db, gid)
    if p is None:
        return JSONResponse({"error": "No encontrado."}, status_code=404, headers=_SIN_CACHE)
    es_admin = grupos.admin_de(p[0], p[1])
    if not es_admin:
        revisar(db, gid, hoy_de(request, db, usuario))   # an arrival nobody has opened yet counts: the member may then pick the next route
    viaje_ahora = viaje_de(db, gid, bloquear=True)   # locked: a member cannot slip in while the admin starts a route
    if not puede_elegir(es_admin, viaje_ahora, cambio_auto(db, viaje_ahora, hoy_de(request, db, usuario))):
        return JSONResponse({"error": "Solo quien administra el grupo."}, status_code=403, headers=_SIN_CACHE)
    pais, ruta = str(form.get("pais") or ""), str(form.get("ruta") or "")
    version = version_pedida(form, ruta)
    if version is None:
        return JSONResponse({"error": "version"}, status_code=400, headers=_SIN_CACHE)
    if pais in orden.TRIPS:   # an ordered trip: only a group with the switch on; for the rest it does not exist
        return _elegir_orden(gid, request, usuario, db, p, es_admin, pais, ruta, version)
    ruta = id_de_version(ruta, version)
    if ruta_de(pais, ruta) is None:
        return JSONResponse({"error": "ruta"}, status_code=400, headers=_SIN_CACHE)
    en_curso = viaje_de(db, gid)
    if en_curso is not None and en_curso.ruta is not None and version_de(en_curso.ruta) != version:   # the version is chosen at the start
        return JSONResponse({"error": "version"}, status_code=400, headers=_SIN_CACHE)
    sentido = str(form.get("sentido") or "ida")
    if sentido != "regreso" and not viaje_niveles.puede_elegir(db, pais, ruta, _Datos.leer_tramos(db, en_curso), grupo_id=gid):
        return JSONResponse({"error": "nivel"}, status_code=400, headers=_SIN_CACHE)
    if sentido not in v.SENTIDOS or (sentido == "regreso" and en_curso is None):
        return JSONResponse({"error": "sentido"}, status_code=400, headers=_SIN_CACHE)
    hoy = hoy_de(request, db, usuario)
    try:
        try:
            elegir(db, gid, pais, ruta, hoy, sentido, request.app.state.reloj)
            _linea_ruta(db, gid, usuario.id, pais, ruta, sentido)
            db.commit()
        except IntegrityError:   # otra pestaña lo inició al mismo tiempo: se trata como un cambio de ruta
            db.rollback()
            if not puede_elegir(es_admin, viaje_de(db, gid, bloquear=True), cambio_auto(db, viaje_de(db, gid), hoy)):
                return JSONResponse({"error": "Solo quien administra el grupo."}, status_code=403, headers=_SIN_CACHE)
            elegir(db, gid, pais, ruta, hoy, sentido, request.app.state.reloj)
            _linea_ruta(db, gid, usuario.id, pais, ruta, sentido)
            db.commit()
    except ValueError:
        db.rollback()
        return JSONResponse({"error": "ruta"}, status_code=400, headers=_SIN_CACHE)
    return JSONResponse(armar(db, request, usuario, p[0], True), headers=_SIN_CACHE)


def _elegir_orden(gid: int, request: Request, usuario, db, p, es_admin: bool, pais: str, ruta: str, version: str) -> JSONResponse:
    """`/api/grupos/{gid}/viaje/elegir` on an ordered trip: starts it (no `ruta`: the stage the order rule gives) or changes stage by hand. 400 `ruta`
    when the group has not the switch or the stage does not exist, 400 `etapa_cerrada` (names the stage to finish first) when it is closed, 403 when
    this member may not change it now."""
    if not viaje_etapas_grupo.tiene(p[0]):
        return JSONResponse({"error": "ruta"}, status_code=400, headers=_SIN_CACHE)
    hoy = hoy_de(request, db, usuario)
    viaje_ahora = viaje_de(db, gid, bloquear=True)
    if not viaje_etapas_grupo.puede_elegir(es_admin, viaje_ahora, _Datos.leer_tramos(db, viaje_ahora), hoy):
        return JSONResponse({"error": "Solo quien administra el grupo."}, status_code=403, headers=_SIN_CACHE)
    try:
        viaje_etapas_grupo.elegir(db, gid, pais, ruta or None, hoy, version, request.app.state.reloj)
        db.commit()
    except viaje_etapas_grupo.EtapaCerrada as cerrada:
        db.rollback()
        nombre = orden.route(pais, cerrada.terminar, None, request.state.idioma)["nombre"]
        return JSONResponse({"error": "etapa_cerrada", "terminar": {"id": cerrada.terminar, "nombre": nombre},
                             "mensaje": _t(request, "viaje.etapa_cerrada", etapa=nombre)}, status_code=400, headers=_SIN_CACHE)
    except ValueError:
        db.rollback()
        return JSONResponse({"error": "ruta"}, status_code=400, headers=_SIN_CACHE)
    return JSONResponse(armar(db, request, usuario, p[0], es_admin), headers=_SIN_CACHE)


@router.post("/api/grupos/{gid}/viaje/abandonar")
def abandonar_ruta(gid: int, request: Request, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    """Solo el admin del grupo: deja la ruta en curso (`ruta`) y el viaje queda sin ruta; repetirlo o mandar una que ya no es la actual no
    cambia nada. 403 si no es admin, 404 si no es del grupo, 400 sin `ruta`."""
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401, headers=_SIN_CACHE)
    p = grupos.propio(None, usuario, db, gid)
    if p is None:
        return JSONResponse({"error": "No encontrado."}, status_code=404, headers=_SIN_CACHE)
    if not grupos.admin_de(p[0], p[1]):
        return JSONResponse({"error": "Solo quien administra el grupo."}, status_code=403, headers=_SIN_CACHE)
    ruta = str(form.get("ruta") or "")
    if not ruta:
        return JSONResponse({"error": "ruta"}, status_code=400, headers=_SIN_CACHE)
    abandonar(db, gid, ruta, hoy_de(request, db, usuario))
    db.commit()
    return JSONResponse(armar(db, request, usuario, p[0], True), headers=_SIN_CACHE)
