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
import math
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import viaje as datos_viaje
from dashboard import vestuario as vestuario_motor
from dashboard import viaje as v
from dashboard.fechas import lunes

from . import ajustes_web, grupos, perfil, tubo, vestuario, viaje_km, viaje_lugares
from .deps import actual, formulario, get_db
from .modelos import Grupo, MiembroGrupo, Sello, Viaje, ViajeTramo
from .viaje import SEMANAS_META, _duracion, _en_mapa, _escenas, _lado, _mapa, _num, _ruta, _t, pasaporte, vista_otra, vista_propia
from .viaje_estado import camino_de, lugares_de, rutas_inscritas, sentido_de
from .viaje_estado import viaje_de as viaje_personal

log = logging.getLogger(__name__)
router = APIRouter()
_SIN_CACHE = {"Cache-Control": "no-store"}
COLORES = 12   # tantos como miembros caben en un grupo (`grupos.MAX_MIEMBROS`)
EN_ESCENAS, EN_MAPA = 6, 3   # cuántos corredores salen como máximo en las escenas y en el mapa (el resto, «+N»)
DIAS_LLEGO = 3   # en Hoy, «¡Llegaron!» se quita solo pasados estos días desde la última llegada


def hoy_de(request: Request, db: Session, usuario) -> date:
    return ajustes_web.hoy_de(request.app.state.reloj, ajustes_web.crudo_de(db, usuario))


def viaje_de(db: Session, grupo_id: int, bloquear: bool = False) -> Viaje | None:
    """`bloquear`: toma la fila hasta el commit (todo lo que abre o cierra tramos), para que dos a la vez no dejen dos abiertos."""
    q = select(Viaje).where(Viaje.grupo_id == grupo_id)
    return db.scalar(q.with_for_update().execution_options(populate_existing=True) if bloquear else q)


def ruta_de(pais: str, ruta_id: str | None, idioma: str = "es") -> dict | None:
    """Una ruta de grupo o, si no, una personal del país (el grupo puede elegir las dos). Las de grupo mandan si el id se repite."""
    if not ruta_id or pais not in datos_viaje.PAISES:
        return None
    return datos_viaje.ruta_de(pais, ruta_id, grupo=True, idioma=idioma) or datos_viaje.ruta_de(pais, ruta_id, idioma=idioma)


def _rutas_del_pais(pais: str, idioma: str = "es") -> list[dict]:
    p = datos_viaje.cargar(pais, idioma)
    ids = {r["id"] for r in p["grupo"]}
    return list(p["grupo"]) + [r for r in p["rutas"] if r["id"] not in ids]


class _Datos:
    """Lo que hace falta para contar: los tramos del viaje, los km de cada persona y (si se pide) los miembros. Pocas consultas fijas."""

    def __init__(self, db: Session, viaje: Viaje | None, grupo_id: int, hoy: date | None = None, miembros: bool = False):
        self.tramos: list[ViajeTramo] = self.leer_tramos(db, viaje)
        self.miembros = grupos.miembros_de(db, grupo_id) if miembros else []
        activos = {u.id for m, u in self.miembros if not m.pausado}
        self.fotos: dict[int, str] = {}   # la llena `armar`
        self.relojes: set[int] = set()   # quiénes tienen Garmin conectado (con `fotos`)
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
        return v.km_tramo(self.suyas(t), t.desde, t.descuento_km, t.km_fijo)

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
    ruta = ruta_de(viaje.pais, viaje.ruta)
    if ruta is None:
        return None
    propios = _de_la_ruta(d.tramos, viaje.ruta, viaje.sentido or "ida")
    fijos = sum(t.km_fijo or 0.0 for t in propios if t.cerrado)
    eventos = []
    for t in propios:
        if not t.cerrado:
            eventos += [(f, t.usuario_id or 0, t.id, km) for f, km in v.eventos_netos(d.suyas(t), t.desde, t.descuento_km)]
    cr = v.llegada_grupo(fijos, eventos, ruta["km"])
    return {**cr, "ruta": ruta} if cr is not None else None


def _revisar(db: Session, viaje: Viaje, d: _Datos, hoy: date | None) -> dict | None:
    """Si ya se cruzó la meta: fija los km de todos (la actividad que cruza se recorta), marca la vuelta como terminada, deja el viaje sin
    ruta y da el sello (fecha de esa actividad) a quien aportó 1 km o más; si ya lo tenía, le suma una ida o un regreso. Con dos aperturas a
    la vez, la segunda ve la fila ya cambiada."""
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
    ruta, sentido = bloq.ruta, bloq.sentido or "ida"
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
    uids = [u for u, km in km_de.items() if km >= 1.0]
    ya = set(db.scalars(select(Sello.usuario_id).where(Sello.ruta == ruta, Sello.clave == clave, Sello.usuario_id.in_(uids)))) if uids else set()
    nombre = db.get(Grupo, bloq.grupo_id).nombre
    regreso = sentido == "regreso"
    if ya:
        columna = Sello.regresos if regreso else Sello.idas
        db.execute(update(Sello).where(Sello.ruta == ruta, Sello.clave == clave, Sello.usuario_id.in_(ya)).values(
            {columna: columna + 1, **({} if regreso else {"de_paso": None})}))   # la llegada real quita lo de «de paso»
    for u in uids:
        if u in ya:
            continue
        try:
            with db.begin_nested():
                db.add(Sello(usuario_id=u, pais=bloq.pais, ruta=ruta, clave=clave, grupo_nombre=nombre, fecha=fecha,
                             idas=0 if regreso else 1, regresos=1 if regreso else 0))   # sin idas: entró después de la ida
        except IntegrityError:
            pass
    db.flush()
    return {"ruta": ruta, "fecha": fecha}


def _lugares(db: Session, viaje: Viaje, d: _Datos) -> None:
    """Anota por qué lugares ha pasado cada quien (ver `viaje_lugares`; solo cuenta la ida). Sin nada nuevo no consulta ni escribe."""
    ruta = ruta_de(viaje.pais, viaje.ruta) if viaje.sentido != "regreso" else None
    km = sum(d.km_vivo(t) for t in _de_la_ruta(d.tramos, viaje.ruta, "ida")) if ruta else 0.0
    viaje_lugares.revisar(db, d.tramos, f"g{viaje.grupo_id}", ruta, km)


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


# --- ganchos (grupos.py y cuenta.py): no hacen nada si el grupo no tiene viaje ---------------------------------------------------

def _km_de_hoy(db: Session, uids, hoy: date) -> dict[int, float]:
    return {u: sum(km for f, km in acts if f == hoy) for u, acts in viaje_km.de_personas(db, uids, hoy).items()}


def entra(db: Session, grupo_id: int, usuario_id: int, hoy: date) -> None:
    """Entró al grupo o volvió de una pausa: si el viaje está en camino y no tiene tramo abierto, abre uno desde hoy con lo ya hecho hoy."""
    viaje = viaje_de(db, grupo_id, bloquear=True)
    if viaje is None or viaje.ruta is None:
        return
    if db.scalar(select(ViajeTramo.id).where(ViajeTramo.viaje_id == viaje.id, ViajeTramo.usuario_id == usuario_id,
                                             ViajeTramo.cerrado.is_(False))) is not None:
        return
    db.add(ViajeTramo(viaje_id=viaje.id, ruta=viaje.ruta, usuario_id=usuario_id, desde=hoy, descuento_km=0.0,
                      previo_km=_km_de_hoy(db, [usuario_id], hoy)[usuario_id], sentido=viaje.sentido))
    db.flush()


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
        t.km_fijo = round(v.km_tramo(acts, t.desde, t.descuento_km), 3)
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

def _marca(viaje: Viaje, ruta_id: str, hoy: date, sentido: str) -> ViajeTramo:
    """Si al elegir la ruta nadie está compartiendo, no se abre ningún tramo: este, vacío y sin persona, deja dicho que el grupo la empezó
    (su escena de salida no se vuelve a esconder al cambiar de ruta)."""
    return ViajeTramo(viaje_id=viaje.id, ruta=ruta_id, usuario_id=None, desde=hoy, descuento_km=0.0, km_fijo=0.0, cerrado=True,
                      lugares_km=viaje_lugares.CERRADO, sentido=sentido)


def elegir(db: Session, grupo_id: int, pais: str, ruta_id: str, hoy: date, sentido: str = "ida") -> None:
    """Inicia el viaje, cambia de ruta o de sentido, o empieza la siguiente tras llegar o abandonar (nunca empieza sola). ValueError si el país,
    la ruta o el sentido no existen, o si se pide un regreso que aún no está abierto. Al cambiar se fijan los km de cada tramo y se abre otro con el mismo `desde` y descuento = lo ya gastado; así, al volver a una
    ruta se sigue donde se iba. Sin tramos abiertos (inicio, tras llegar o tras abandonar): `desde` = hoy y, si el viaje ya existía, sin lo ya
    hecho hoy (`previo_km`)."""
    ruta = ruta_de(pais, ruta_id)
    if ruta is None or sentido not in v.SENTIDOS:
        raise ValueError("ruta desconocida")
    viaje = viaje_de(db, grupo_id, bloquear=True)
    if viaje is None and sentido == "regreso":
        raise ValueError("sin regreso")
    miembros = grupos.miembros_de(db, grupo_id)
    activos = [u.id for m, u in miembros if not m.pausado]
    if viaje is None:
        viaje = Viaje(grupo_id=grupo_id, pais=pais, ruta=ruta_id, desde=hoy, sentido=sentido)
        db.add(viaje)
        db.flush()
        db.add_all(ViajeTramo(viaje_id=viaje.id, ruta=ruta_id, usuario_id=u, desde=hoy, descuento_km=0.0, sentido=sentido) for u in activos)
        if not activos:
            db.add(_marca(viaje, ruta_id, hoy, sentido))
        db.flush()
        return
    d = _Datos(db, viaje, grupo_id)
    _revisar(db, viaje, d, hoy)   # primero: la ida que se acaba de terminar ya abre su regreso
    if viaje.pais != pais:   # otro país solo al llegar (sin ruta en curso): lo hecho y los sellos de antes se quedan donde estaban
        if viaje.ruta is not None:
            raise ValueError("otro país")
        viaje.pais = pais
    if sentido == "regreso" and not puede_regreso(pais, ruta, _terminadas(d.tramos, "ida") | _idas_selladas(db, grupo_id)):
        raise ValueError("sin regreso")
    if viaje.ruta == ruta_id and (viaje.sentido or "ida") == sentido:
        return
    seguir: dict[int, ViajeTramo] = {}
    for t in d.tramos:
        if not t.cerrado:
            t.km_fijo = round(d.km_vivo(t), 3)
            t.cerrado = True
            seguir[t.usuario_id] = t
    hechos = _km_de_hoy(db, [u for u in activos if u not in seguir], hoy)
    for u in activos:
        ant = seguir.get(u)
        desde, descuento, previo = (ant.desde, (ant.descuento_km or 0.0) + (ant.km_fijo or 0.0), ant.previo_km) if ant \
            else (hoy, 0.0, hechos.get(u, 0.0))
        db.add(ViajeTramo(viaje_id=viaje.id, ruta=ruta_id, usuario_id=u, desde=desde, descuento_km=descuento, previo_km=previo,
                          sentido=sentido))
    if not activos:
        db.add(_marca(viaje, ruta_id, hoy, sentido))
    viaje.ruta = ruta_id
    viaje.sentido = sentido
    viaje.abandonado = False
    db.flush()
    revisar(db, grupo_id, hoy, commit=False)


def abandonar(db: Session, grupo_id: int, ruta_id: str, hoy: date) -> None:
    """Deja la ruta en curso y el viaje del grupo queda sin ruta: se fijan los km de cada tramo, sin sellos ni llegada. Antes se revisa la
    llegada (si ya habían llegado, cuenta como llegada). Idempotente: solo actúa si `ruta_id` sigue siendo la ruta en curso."""
    viaje = viaje_de(db, grupo_id, bloquear=True)
    if viaje is None:
        return
    revisar(db, grupo_id, hoy, commit=False)
    if viaje.ruta is None or viaje.ruta != ruta_id:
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

def _vuelta_terminada(tramos: list[ViajeTramo], ruta: dict, sentido: str) -> list[ViajeTramo]:
    """Los tramos de la última vuelta terminada de esa ruta en ese sentido (las vueltas se separan donde los km fijos suman la ruta)."""
    vueltas, actual_, acum = [], [], 0.0
    for t in (t for t in tramos if t.ruta == ruta["id"] and sentido_de(t) == sentido and t.terminado):
        actual_.append(t)
        acum += t.km_fijo or 0.0
        if acum >= ruta["km"] - 0.01:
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
    filas_t = [{"usuario_id": t.usuario_id, "nombre": grupos.nombre_de(activos[t.usuario_id]) if t.usuario_id in activos else None,
                "km": d.km_vivo(t), "cerrado": t.usuario_id not in activos} for t in tramos]
    con_tramo = {t.usuario_id for t in tramos}
    filas_t += [{"usuario_id": uid, "nombre": grupos.nombre_de(u), "km": 0.0, "cerrado": False} for uid, u in activos.items() if uid not in con_tramo]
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
                         "pct": pcts[i], "yo": f["usuario_id"] == yo})
    salen, pueden = v.peloton([{"color": color[f["usuario_id"]], "foto": d.fotos.get(f["usuario_id"]), "reloj": f["usuario_id"] in d.relojes, "km": f["bruto"],
                                "yo": f["usuario_id"] == yo, "viste": d.viste.get(f["usuario_id"])} for f in nombrados], EN_ESCENAS, EN_MAPA)
    corredores = [{"color": q["color"], "foto": q["foto"], "reloj": q["reloj"], "mapa": q["mapa"], "yo": q["yo"], **({"viste": q["viste"]} if q["viste"] else {})}
                  for q in salen]
    peloton = {"corredores": corredores, "mas_mapa": pueden - sum(q["mapa"] for q in corredores), "mas": pueden - len(corredores)}
    return personas, {"km": kms[-1], "pct": pcts[-1]}, peloton


def resumen(db: Session, grupo_id: int, admin: bool, idioma: str = "es") -> dict | None:
    """Lo mínimo para la tarjeta de la página del grupo: {estado, ruta: nombre|None, sentido}. En el regreso, `ruta` es el lugar al que se
    regresa. Una consulta (dos al llegar, para el nombre). Sin viaje solo el admin lo ve (para empezarlo); a los demás sale None y no hay
    tarjeta. No cuenta km ni revisa la llegada."""
    viaje = viaje_de(db, grupo_id)
    if viaje is None:
        return {"estado": "sin_empezar", "ruta": None, "sentido": "ida"} if admin else None
    if viaje.ruta:
        estado, ruta_id, sentido = "en_camino", viaje.ruta, viaje.sentido or "ida"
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


def _paso(zona: str, vista: dict, d: "_Datos", tramos: list[ViajeTramo], idioma: str = "es", sentido: str = "ida") -> dict | None:
    """El globito de «cosa nueva» de quien mira en un viaje de grupo en camino: la cosa del último lugar que cruzó el grupo con los km de `tramos`
    (la ruta ya vista en su sentido). Nada del viaje personal de nadie ni de los demás. -> {cosa, nombre, dato} o None."""
    return vestuario_motor.paso(zona, vista, sum(d.km_vivo(t) for t in tramos), idioma, sentido)


def _viste_de(db: Session, d: "_Datos", zona: str | None) -> None:
    """Llena `d.viste` con lo que lleva cada miembro sin pausar en `zona` (una sola consulta para todo el grupo; sin zona, nadie lleva nada)."""
    d.viste = vestuario.de_varias(db, [u.id for m, u in d.miembros if not m.pausado], zona)


def monitos(db: Session, grupo_id: int, yo: int, hoy: date) -> list[dict]:
    """Los monitos grandes de la página del grupo (`GET /api/grupos/<id>` › `monitos`), todos (hasta `grupos.MAX_MIEMBROS`), cada uno con su
    `turno` según `v.peloton` (tú, más km, con foto, alfabético; el JS pinta los que quepan). Con viaje en camino cuentan los km de la vuelta en curso; si no, los de
    esta semana (correr y caminar). Solo miembros sin pausa; quien mira en pausa sale solo. En orden alfabético, sin km.
    -> [{nombre (el de pila), foto, color, yo, turno, viste?}]"""
    viaje = viaje_de(db, grupo_id)
    d = _Datos(db, viaje, grupo_id, miembros=True)
    activos = {u.id: u for m, u in d.miembros if not m.pausado}
    if yo not in activos:
        activos = {u.id: u for m, u in d.miembros if u.id == yo}
    if viaje is not None and viaje.ruta:
        km: dict[int, float] = {}
        for t in _de_la_ruta(d.tramos, viaje.ruta, viaje.sentido or "ida"):
            if t.usuario_id in activos:
                km[t.usuario_id] = km.get(t.usuario_id, 0.0) + d.km_vivo(t)
    else:
        km = {u: sum(k for _, k in acts) for u, acts in viaje_km.de_personas(db, set(activos), lunes(hoy)).items()}
    color = (colores_de((t.usuario_id for t in d.tramos), [*(u.id for m, u in d.miembros if not m.pausado), yo]) if d.tramos
             else colores_de((), [u.id for _, u in d.miembros]))
    nombre = lambda u: (grupos.nombre_de(activos[u]).casefold(), u)   # noqa: E731
    fotos = perfil.urls_foto(db, list(activos))   # una sola consulta, antes de elegir: la foto desempata
    relojes = tubo.con_reloj(db, list(activos))
    _viste_de(db, d, viaje.pais if viaje is not None and (viaje.ruta or not viaje.abandonado) else None)   # grupo sin ruta: sin nada; quien mira en pausa, sin nada
    filas = [{"uid": u, "km": km.get(u, 0.0), "yo": u == yo, "foto": fotos.get(u)} for u in sorted(activos, key=nombre)]
    salen, _ = v.peloton(filas, grupos.MAX_MIEMBROS, grupos.MAX_MIEMBROS)
    return [{"nombre": (activos[f["uid"]].nombre or grupos.nombre_de(activos[f["uid"]])).split()[0], "foto": f["foto"], "reloj": f["uid"] in relojes,
             "color": color[f["uid"]], "yo": f["yo"], "turno": f["turno"], **({"viste": d.viste[f["uid"]]} if f["uid"] in d.viste else {})} for f in salen]


def _corredores_hoy(d: _Datos, tramos: list[ViajeTramo], yo: int) -> list[dict]:
    """Las cabecitas de la tarjeta de Hoy: todas las de quien sigue en el grupo sin pausar (hasta `grupos.MAX_MIEMBROS`), con su `turno`
    según `v.peloton` (el JS pinta las que quepan). Salen la propia primero y los demás en orden alfabético. -> [{foto, reloj, color, turno, viste?}]"""
    activos, color = _colores(d)
    km: dict[int, float] = {}
    for t in tramos:
        if t.usuario_id in activos:
            km[t.usuario_id] = km.get(t.usuario_id, 0.0) + d.km_vivo(t)
    nombre = lambda u: (grupos.nombre_de(activos[u]).casefold(), u)   # noqa: E731
    filas = [{"uid": u, "km": km.get(u, 0.0), "yo": u == yo, "foto": d.fotos.get(u)} for u in sorted(activos, key=nombre)]
    salen, _ = v.peloton(filas, grupos.MAX_MIEMBROS, grupos.MAX_MIEMBROS)
    salen.sort(key=lambda f: not f["yo"])   # estable: la propia primero, los demás alfabético
    return [{"foto": f["foto"], "reloj": f["uid"] in d.relojes, "color": color[f["uid"]], "turno": f["turno"],
             **({"viste": d.viste[f["uid"]]} if f["uid"] in d.viste else {})} for f in salen]


def _tarjeta_hoy(db: Session, grupo_id: int, yo: int, hoy: date, idioma: str) -> dict | None:
    """La tarjeta de Hoy de un grupo (sin su id ni su nombre) o None si no hay nada que mostrar. Revisa la llegada y hace commit."""
    viaje = viaje_de(db, grupo_id)
    if viaje is None:
        return None
    d = _Datos(db, viaje, grupo_id, miembros=True)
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
        ruta_id, sentido = viaje.ruta, viaje.sentido or "ida"
    ruta = ruta_de(viaje.pais, ruta_id, idioma)
    if ruta is None:
        return None
    pais, vista = _lado(datos_viaje.cargar(viaje.pais, idioma), ruta, sentido)
    tramos = _vuelta_terminada(d.tramos, ruta, sentido) if llego else _de_la_ruta(d.tramos, ruta_id, sentido)
    d.fotos = perfil.urls_foto(db, [u.id for m, u in d.miembros if not m.pausado])
    d.relojes = tubo.con_reloj(db, [u.id for m, u in d.miembros if not m.pausado])
    _viste_de(db, d, viaje.pais)
    avance = {"km": ruta["km"]} if llego else camino_de(vista, sum(d.km_vivo(t) for t in tramos))
    paso = None if llego else _paso(viaje.pais, vista, d, tramos, idioma, sentido)
    if paso:
        avance["paso"] = paso
    return {"estado": "llego" if llego else "en_camino", "ruta_id": ruta["id"], "ruta": vista["nombre"], "sentido": sentido,
            "total": ruta["km"], "lugares": lugares_de(pais["inicio"], vista, viaje.pais, avance["km"], idioma, sentido), "corredores": _corredores_hoy(d, tramos, yo), "zona": viaje.pais, **avance}


def para_hoy(db: Session, usuario, hoy: date, idioma: str = "es") -> list[dict]:
    """Lo que Hoy sabe de los viajes de grupo (`ui.viajes_grupo`): una tarjeta por cada grupo de la persona (donde no esté en pausa) con
    viaje en curso o recién llegado, ordenadas por nombre de grupo. Abrirla revisa la llegada (`_revisar`, idempotente): los sellos salen al
    abrir Hoy. En el regreso, `ruta` es el lugar al que se regresa y `lugares` van en ese orden.
    Lista blanca exacta y sin fechas: en_camino {estado, grupo_id, grupo, ruta_id, ruta, sentido, km, total, lugares, corredores, zona, pct,
    falta: {lugar, km}, paso? {cosa, nombre, dato}} (el globito de quien mira; cada corredor trae su `viste`) | llego (lo mismo sin pct, falta ni paso, con km = total; hasta `DIAS_LLEGO` días tras la última llegada, `viajes.llegada`; sin ella, la fecha del sello del grupo).
    Un grupo que truena se omite y se registra: Hoy nunca se cae por el viaje."""
    yo = usuario.id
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
            tarjeta = _tarjeta_hoy(db, gid, yo, hoy, idioma)
        except Exception:   # noqa: BLE001 - un grupo que truena no esconde los demás
            log.exception("ui.viajes_grupo del grupo %s", gid)
            db.rollback()
            continue
        if tarjeta is not None:
            salida.append({"grupo_id": gid, "grupo": nombre, **tarjeta})
    return salida


def armar(db: Session, request: Request, usuario, grupo: Grupo, admin: bool, pais_id: str | None = None) -> dict:
    """El estado del viaje del grupo, para quien lo mira (revisa la llegada primero). Es lo único que sale por la API. `pais_id` (`?pais=`, lista
    blanca) solo cambia lo que se ve antes de empezar, sin ruta (`sin_ruta`, tras abandonar) o tras llegar (`previa`); con el viaje en camino
    manda el país del viaje, salvo que `?pais=` pida mirar (`previa` y `textos.mirando`: solo mirar, nada se guarda)."""
    hoy = hoy_de(request, db, usuario)
    idioma = request.state.idioma
    viaje = viaje_de(db, grupo.id)
    d = _Datos(db, viaje, grupo.id, hoy, miembros=True)
    if viaje is not None:
        _revisar(db, viaje, d, hoy)
        _lugares(db, viaje, d)
        db.commit()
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
    rutas = _rutas_del_pais(pais_id, idioma)
    ritmo = sum(v.ritmo_semanal(d.acts.get(u.id, []), hoy) for m, u in d.miembros if not m.pausado)
    en_curso = viaje.ruta if viaje is not None else None
    avance, avance_r = ({r["id"]: sum(d.km_vivo(t) for t in _de_la_ruta(d.tramos, r["id"], s)) for r in rutas} for s in v.SENTIDOS)
    regresadas = _terminadas(d.tramos, "regreso")
    hechas = _terminadas(d.tramos, "ida") | regresadas
    idas_hechas = _terminadas(d.tramos, "ida") | _idas_selladas(db, grupo.id) if viaje_real is not None else set()
    de_regreso = {t.ruta for t in d.tramos if sentido_de(t) == "regreso"}
    empezadas = {t.ruta for t in d.tramos} | ({viaje_real.ruta} if viaje_real is not None and viaje_real.ruta else set())
    pendientes = [r for r in rutas if r["id"] not in hechas] or rutas
    recomendada = v.recomendada(pendientes, ritmo, SEMANAS_META)
    terminada = d.tramos[-1].ruta if viaje is not None and en_curso is None and not suelto and d.tramos else None
    estado = "sin_empezar" if viaje is None else "en_camino" if en_curso else "sin_ruta" if suelto else "llego"
    sentido = (viaje.sentido or "ida") if en_curso else sentido_de(d.tramos[-1]) if terminada else "ida"
    _viste_de(db, d, pais_id if estado in ("en_camino", "llego") else None)   # lo que lleva cada quien en la zona que se mira; sin ruta, sin nada
    ruta = ruta_de(pais_id, en_curso or terminada, idioma) if viaje is not None else None
    km = (min((avance_r if sentido == "regreso" else avance).get(en_curso, 0.0), ruta["km"]) if en_curso and ruta
          else ruta["km"] if ruta else 0.0)
    pv, rv = _lado(pais, ruta, sentido) if ruta else (pais, None)   # como se lee en el sentido en que van
    av = v.avance(rv, km) if ruta else None

    textos = {"resumen": "", "siguiente": "", "ritmo": "", "mapa_alt": "", "llego_t": "", "llego_x": ""}
    personas, otros, peloton = [], {"km": 0.0, "pct": 0.0}, None
    if ruta and av:
        textos["resumen"] = _t(request, "viaje.resumen", km=_num(av["km"]), total=_num(ruta["km"]))
        tramos = _de_la_ruta(d.tramos, ruta["id"], sentido) if estado == "en_camino" else _vuelta_terminada(d.tramos, ruta, sentido)
        personas, otros, peloton = _personas(d, tramos, ruta["km"], usuario.id, av["km"], av["pct"])
        if estado == "en_camino":
            if av["siguiente"]:
                textos["siguiente"] = _t(request, "viaje.g_faltan_para", km=_num(max(1, math.ceil(av["siguiente"]["km"] - km))), lugar=av["siguiente"]["nombre"])
            dur = _duracion(request, av["faltan"], ritmo)
            textos["ritmo"] = _t(request, "viaje.g_ritmo", dur=dur) if dur else ""
            textos["mapa_alt"] = _t(request, "viaje.g_mapa_alt_camino", pais=pais["nombre"], inicio=pv["inicio"]["nombre"], ruta=rv["nombre"],
                                    km=_num(av["km"]), total=_num(ruta["km"]))
        else:
            textos["llego_t"] = _t(request, "viaje.g_llegaron", ruta=rv["nombre"])
            textos["llego_x"] = _t(request, "viaje.g_regreso_llego_x", lugar=pv["inicio"]["nombre"]) if sentido == "regreso" else ruta["dato"]
            textos["mapa_alt"] = _t(request, "viaje.g_mapa_alt_llego", pais=pais["nombre"], ruta=rv["nombre"])
    else:
        textos["mapa_alt"] = _t(request, "viaje.mapa_alt_vacio", pais=pais["nombre"])
    if estado == "llego":
        textos["ritmo"] = _t(request, "viaje.g_llego_admin" if admin else "viaje.g_llego_miembro")
    if estado == "sin_empezar":
        textos["ritmo"] = "" if mirando else _t(request, "viaje.g_llego_admin" if admin else "viaje.g_llego_miembro") if previa \
            else _t(request, "viaje.g_empezar_admin" if admin else "viaje.g_empezar_miembro")
    if mirando:
        textos["mirando"] = _t(request, "viaje.g_mirando")

    filas = []
    for r in rutas:
        gk, gr = avance[r["id"]], avance_r[r["id"]]
        dur = _duracion(request, r["km"], ritmo)
        detalle = _t(request, "viaje.g_fila", km=_num(r["km"]), dur=dur) if dur else _t(request, "viaje.fila_sin_ritmo", km=_num(r["km"]))
        abre = puede_regreso(pais_id, r, idas_hechas)
        es_la_ruta = ruta is not None and r["id"] == ruta["id"]
        regresada = r["id"] in regresadas

        def vista_en(s: str) -> dict:
            if es_la_ruta and s == sentido:
                base = {**vista_propia(av, textos, estado), "personas": personas, "otros": otros, "peloton": peloton}
            else:
                pl, rl = _lado(pais, r, s)
                lleva, hecha = (gr, regresada) if s == "regreso" else (gk, r["id"] in hechas)
                base = vista_otra(request, pl, rl, lleva, hecha, detalle, estado, textos["ritmo"], "viaje.g_")
                suyos = _de_la_ruta(d.tramos, r["id"], s) if viaje is not None else []
                quienes, resto, corren = _personas(d, suyos, r["km"], usuario.id, base["km"], base["pct"])
                if viaje is None:   # sin viaje no hay reparto, pero en la salida ya se ve quiénes irían
                    quienes, resto = [], {"km": 0.0, "pct": 0.0}
                base |= {"personas": quienes, "otros": resto, "peloton": corren}
            return _en_mapa(request, pais, r, base, s)

        suyo = sentido if es_la_ruta else "ida"
        filas.append({**_ruta(r), "avance_km": round(min(gk, r["km"]), 1), "pct": round(min(100.0, gk / r["km"] * 100), 1),
                      "regreso_km": round(min(gr, r["km"]), 1), "regreso_pct": round(min(100.0, gr / r["km"] * 100), 1),
                      "hecha": r["id"] in hechas, "recomendada": r["id"] == recomendada and r["id"] not in hechas,
                      "en_curso": r["id"] == en_curso, "detalle": detalle, "sentido": suyo, "puede_regreso": abre,
                      "vista": vista_en(suyo), "sentidos": {s: vista_en(s) for s in v.SENTIDOS} if abre else None,
                      "escenas": _escenas(pais, r, r["id"] in empezadas, r["id"] in hechas),
                      "escenas_regreso": _escenas(pais, r, r["id"] in de_regreso, regresada, "regreso")})
    fila = next((x for x in filas if ruta and x["id"] == ruta["id"]), None)
    en_ruta = {**_ruta(ruta), **{k: fila[k] for k in ("sentido", "puede_regreso", "escenas", "escenas_regreso")}} if fila else None
    paso = vestuario_motor.paso(pais_id, rv, av["km"], idioma, sentido) if estado == "en_camino" and av else None   # el globito de quien mira
    return {**({"paso": paso} if paso else {}), "estado": estado, "puede_elegir": admin, "pais": {"id": pais_id, "nombre": pais["nombre"], "corto": pais["corto"], "variante": datos_viaje.variante_de(pais, idioma)},
            "paises": [{"id": p, "corto": datos_viaje.cargar(p, idioma)["corto"]} for p in datos_viaje.PAISES], "previa": previa,
            "mapa": _mapa(pais), "ruta": en_ruta,
            "km": av["km"] if av else 0.0, "pct": av["pct"] if av else 0.0, "faltan": av["faltan"] if av else 0.0,
            "textos": textos, "rutas": filas, "personas": personas, "otros": otros,
            "pasaporte": _pasaporte_de(db, request, usuario, hoy)}


def _pasaporte_de(db: Session, request: Request, usuario, hoy: date) -> dict:
    """El pasaporte personal de quien mira (el mismo de `/api/viaje`); nunca el de otro miembro."""
    mio = viaje_personal(db, usuario)
    return pasaporte(db, request, usuario, hoy, rutas_inscritas(db, mio), rutas_inscritas(db, mio, "regreso"))


@router.get("/api/grupos/{gid}/viaje")
def ver(gid: int, request: Request, pais: str | None = None, usuario=Depends(actual), db=Depends(get_db)):
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401, headers=_SIN_CACHE)
    p = grupos.propio(None, usuario, db, gid)
    if p is None:
        return JSONResponse({"error": "No encontrado."}, status_code=404, headers=_SIN_CACHE)
    return JSONResponse(armar(db, request, usuario, p[0], p[1].rol == "admin", pais), headers=_SIN_CACHE)


@router.post("/api/grupos/{gid}/viaje/elegir")
def elegir_ruta(gid: int, request: Request, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    """Solo el admin del grupo: inicia, cambia de ruta o empieza la siguiente, en `sentido` «ida» (si no viene) o «regreso». 403 si no es
    admin, 404 si no es del grupo, 400 si el país, la ruta o el sentido no existen, o si el regreso aún no está abierto."""
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401, headers=_SIN_CACHE)
    p = grupos.propio(None, usuario, db, gid)
    if p is None:
        return JSONResponse({"error": "No encontrado."}, status_code=404, headers=_SIN_CACHE)
    if p[1].rol != "admin":
        return JSONResponse({"error": "Solo quien administra el grupo."}, status_code=403, headers=_SIN_CACHE)
    pais, ruta = str(form.get("pais") or ""), str(form.get("ruta") or "")
    if ruta_de(pais, ruta) is None:
        return JSONResponse({"error": "ruta"}, status_code=400, headers=_SIN_CACHE)
    sentido = str(form.get("sentido") or "ida")
    if sentido not in v.SENTIDOS or (sentido == "regreso" and viaje_de(db, gid) is None):
        return JSONResponse({"error": "sentido"}, status_code=400, headers=_SIN_CACHE)
    hoy = hoy_de(request, db, usuario)
    try:
        try:
            elegir(db, gid, pais, ruta, hoy, sentido)
            db.commit()
        except IntegrityError:   # otra pestaña lo inició al mismo tiempo: se trata como un cambio de ruta
            db.rollback()
            elegir(db, gid, pais, ruta, hoy, sentido)
            db.commit()
    except ValueError:
        db.rollback()
        return JSONResponse({"error": "ruta"}, status_code=400, headers=_SIN_CACHE)
    return JSONResponse(armar(db, request, usuario, p[0], True), headers=_SIN_CACHE)


@router.post("/api/grupos/{gid}/viaje/abandonar")
def abandonar_ruta(gid: int, request: Request, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    """Solo el admin del grupo: deja la ruta en curso (`ruta`) y el viaje queda sin ruta; repetirlo o mandar una que ya no es la actual no
    cambia nada. 403 si no es admin, 404 si no es del grupo, 400 sin `ruta`."""
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401, headers=_SIN_CACHE)
    p = grupos.propio(None, usuario, db, gid)
    if p is None:
        return JSONResponse({"error": "No encontrado."}, status_code=404, headers=_SIN_CACHE)
    if p[1].rol != "admin":
        return JSONResponse({"error": "Solo quien administra el grupo."}, status_code=403, headers=_SIN_CACHE)
    ruta = str(form.get("ruta") or "")
    if not ruta:
        return JSONResponse({"error": "ruta"}, status_code=400, headers=_SIN_CACHE)
    abandonar(db, gid, ruta, hoy_de(request, db, usuario))
    db.commit()
    return JSONResponse(armar(db, request, usuario, p[0], True), headers=_SIN_CACHE)
