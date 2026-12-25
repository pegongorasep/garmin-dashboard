"""Prizes per zone (docs/PLAN_BAILES.md B2, docs/PLAN_RUTAS_CAMINATA.md R3): points in each zone, the stored prizes and their revision.

R3: prizes come from POINTS, not km (`puntos_de`): region zone = distinct routes finished (any stamp with an arrival: personal, group or «de paso»; the
group stamp `g<id>` is given to whoever was in the group when it arrived, no minimum km); camino zone = its `puntos` places reached (`PasoLugar` or
a route destination). 1, 2, 3 points = dances, 4 = pet (`dashboard.premios.debidos`). The km receipts below (`PremioKm`) are no longer used for prizes.

(Historic, B8) Km in a zone = personal viaje km in that zone + km of every GROUP viaje in that zone the person belongs to (any member's km, but only
what was run since the person joined, `MiembroGrupo.unido`). Three groups in the same zone count three times. Personal tramos keep their
zone after `viaje_estado.cambiar_pais` because the zone comes from each tramo's route, not from `Viaje.pais`.
Clipping group km to «since I joined»: a tramo that began on/after the join day counts whole; one that began before is counted as its km
(the fixed km, or the live ones) minus what its own activities added before the join day (`eventos_netos`, same discount rules as Tu viaje).
That is exact for open tramos and for tramos closed after joining; a tramo closed before joining comes out 0 (its fixed km are all pre-join).
Known approximation: `unido` is a UTC instant, so the join day is its UTC date.
Prizes are never deleted or downgraded. The row (zona «_», clave «inicio») is a per-person mark: the first revision of a person stores what
they already qualify for with `avisado=True` (silent backfill at launch); later ones with `avisado=False` (B7 sends the notices).
B8: km per zone = the sum of receipts (`PremioKm`, one per tramo). `refrescar_recibos` updates the receipts of the tramos the person reaches now and
never deletes: leaving a group or deleting it freezes that group's receipt. The mark «recibos» says the first refresh was done (`estrenar`)."""
import logging
from datetime import date

import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import viaje as datos_viaje
from viaje import orden as viajes_orden
from dashboard import i18n
from dashboard import premios as motor
from dashboard import viaje as v

from . import viaje_km, viajes_en_orden
from .modelos import MiembroGrupo, PasoLugar, Premio, PremioKm, Sello, Usuario, VestuarioPuesto, Viaje, ViajeTramo, ahora

log = logging.getLogger(__name__)
MARCA_ZONA, MARCA_CLAVE = "_", "inicio"   # the per-person «already revised once» row
MARCA_RECIBOS = "recibos"   # (zona «_») the person already has their first prize-km receipts (B8)
CLAVES_TODAS = motor.ROPA + motor.CLAVES + ("oro",)   # in the order of importance: clothes (Baja), dances, pet, gold


def zonas() -> tuple:
    """Every zone with prizes: the zones of `viaje.PAISES` and the ordered trips (Baja California)."""
    return (*datos_viaje.PAISES, *viajes_orden.TRIPS)
RANURA_BAILE = "baile"   # `VestuarioPuesto` slot where the chosen dance is stored (cosa = «baile1».."baile3")


def _zona_de(ruta_id: str, grupo: bool) -> str | None:
    return datos_viaje.buscar_ruta(ruta_id, grupo=grupo)[0]


def _aportes(db: Session, uid: int) -> list[tuple[int, str, int | None, float]]:
    """[(tramo_id, zone, group id or None, km)] for the tramos the person reaches NOW (personal and current groups; a group tramo carries the km
    of its owner, any member). A fixed number of queries (personal tramos, group tramos, 2 for activities)."""
    return [a[:4] for a in _calcular(db, uid, False)]


def _calcular(db: Session, uid: int, solo_mios: bool) -> list[tuple[int, str, int | None, float, str]]:
    """[(tramo_id, zone, group id or None, km, route id)]; `solo_mios`: of the group tramos only the person's own (their km, not the group's)."""
    propios = db.scalars(sa.select(ViajeTramo).join(Viaje, Viaje.id == ViajeTramo.viaje_id).where(Viaje.usuario_id == uid)).all()
    consulta = sa.select(ViajeTramo, MiembroGrupo.unido, Viaje.grupo_id).join(Viaje, Viaje.id == ViajeTramo.viaje_id).join(
        MiembroGrupo, sa.and_(MiembroGrupo.grupo_id == Viaje.grupo_id, MiembroGrupo.usuario_id == uid))
    de_grupo = db.execute(consulta.where(ViajeTramo.usuario_id == uid) if solo_mios else consulta).all()
    trabajos = [(t, False, None, None) for t in propios] + [(t, True, unido.date(), gid) for t, unido, gid in de_grupo]
    de = lambda t, grupo: t.usuario_id if grupo else uid   # noqa: E731 - whose activities fill the tramo (None: deleted account)
    gente = {de(t, g) for t, g, _, _ in trabajos} - {None}
    desdes = [t.desde for t, *_ in trabajos]
    acts = viaje_km.de_personas(db, gente, min(desdes)) if desdes else {}
    out = []
    for t, grupo, unido, gid in trabajos:
        zona = _zona_de(t.ruta, grupo)
        if zona is None:
            continue
        mias = v.sin_previo(acts.get(de(t, grupo), []), t.desde, t.previo_km)
        descuento = viaje_km.descuento_de(t, mias)
        total = v.km_tramo(mias, t.desde, descuento, t.km_fijo)
        if grupo and t.desde < unido:
            antes = sum(k for f, k in v.eventos_netos(mias, t.desde, descuento) if f < unido)
            total = max(0.0, total - antes)
        out.append((t.id, zona, gid, total, t.ruta))
    return out


def refrescar_recibos(db: Session, uid: int) -> None:
    """Upserts the receipt of every tramo the person reaches now. NEVER deletes or touches receipts of other tramos (frozen: a group left or
    deleted). Does not commit."""
    aportes = _aportes(db, uid)
    if not aportes:
        return
    viejos = {r.tramo_id: r for r in db.scalars(sa.select(PremioKm).where(PremioKm.usuario_id == uid, PremioKm.tramo_id.in_([a[0] for a in aportes])))}
    for tramo_id, zona, gid, km in aportes:
        r = viejos.get(tramo_id)
        if r is None:
            db.add(PremioKm(usuario_id=uid, tramo_id=tramo_id, zona=zona, grupo_id=gid, km=km, actualizado=ahora()))
        elif abs(r.km - km) > 1e-9 or r.zona != zona:
            r.km, r.zona, r.actualizado = km, zona, ahora()
    db.flush()


def km_por_zona(db: Session, uid: int) -> dict[str, float]:
    """{zone: km} = the sum of the person's receipts by zone (one query; see the module docstring)."""
    filas = db.execute(sa.select(PremioKm.zona, sa.func.sum(PremioKm.km)).where(PremioKm.usuario_id == uid).group_by(PremioKm.zona)).all()
    return {z: round(float(k), 3) for z, k in filas}


def _alcanzados_todas(db: Session, uid: int) -> dict[str, set]:
    """{zone: ids of the places reached}: places passed (`PasoLugar`, personal and group) and destinations of the routes with a stamp."""
    out: dict[str, set] = {}
    for pais, lugar in db.execute(sa.select(PasoLugar.pais, PasoLugar.lugar).where(PasoLugar.usuario_id == uid)):
        out.setdefault(pais, set()).add(lugar)
    for pais, ruta, clave in db.execute(sa.select(Sello.pais, Sello.ruta, Sello.clave).where(Sello.usuario_id == uid, Sello.idas >= 1)):
        _, r = datos_viaje.buscar_ruta(ruta, grupo=clave != "p")
        if r is not None:
            out.setdefault(pais, set()).add(r["paradas"][-1]["id"])
    return out


def alcanzados_por_zona(db: Session, uid: int) -> dict[str, set]:
    """{zone: ids of the places reached} for every zone, in one pass (the destinations the gold stamp and the passport count)."""
    return _alcanzados_todas(db, uid)


def _antes(a: tuple, b: tuple) -> tuple:
    """The earlier of two (day, origin, route) triples; on the same day the personal origin wins (so a tie never silences a personal prize)."""
    return min(a, b, key=lambda x: (x[0], x[1] != "p", x[1]))


def _fechas_y_origenes(db: Session, uid: int) -> dict[tuple[str, str], tuple[date, str, str]]:
    """{(zone, prize key): (the day the person earned it, the origin that gave it: «p» or «g<id>», the route of that trip)}: the day her Nth point was reached (N = what
    the prize asks, `puntos_para`) and, for the gold stamp, the day the last destination was reached. A point is dated by the first time she
    reached it (`PasoLugar` or a stamp's date, any origin) and belongs to the origin of that first time. Prizes she does not qualify for are
    absent. Two queries."""
    lugares: dict[str, dict[str, tuple[date, str, str]]] = {}
    rutas: dict[str, dict[str, tuple[date, str, str]]] = {}

    def anotar(donde: dict, pais: str, llave: str, fecha, clave: str, ruta: str) -> None:
        par = (fecha, clave, datos_viaje.ruta_base(ruta))
        donde.setdefault(pais, {})[llave] = _antes(par, donde[pais][llave]) if llave in donde.get(pais, {}) else par

    for pais, lugar, clave, fecha, ruta in db.execute(sa.select(PasoLugar.pais, PasoLugar.lugar, PasoLugar.clave, PasoLugar.fecha, PasoLugar.ruta)
                                                      .where(PasoLugar.usuario_id == uid)):
        anotar(lugares, pais, lugar, fecha, clave, ruta)
    for pais, ruta, clave, fecha in db.execute(sa.select(Sello.pais, Sello.ruta, Sello.clave, Sello.fecha).where(Sello.usuario_id == uid, Sello.idas >= 1)):
        anotar(rutas, pais, datos_viaje.ruta_base(ruta), fecha, clave, ruta)
        _, r = datos_viaje.buscar_ruta(ruta, grupo=clave != "p")
        if r is not None:
            anotar(lugares, pais, r["paradas"][-1]["id"], fecha, clave, ruta)
    out: dict[tuple[str, str], tuple[date, str, str]] = {}
    orden = lambda par: (par[0], par[1] != "p", par[1], par[2])   # noqa: E731
    for zona in zonas():
        d = datos_viaje.cargar(zona)
        pares = sorted(rutas.get(zona, {}).values(), key=orden) if d["tipo"] == "region" else sorted(
            (par for lugar, par in lugares.get(zona, {}).items() if lugar in set(d["puntos"])), key=orden)
        for clave, necesita in motor.puntos_para(zona).items():
            if len(pares) >= necesita:
                out[(zona, clave)] = pares[necesita - 1]
        destinos = motor.destinos(zona)
        if destinos <= set(lugares.get(zona, {})):
            out[(zona, "oro")] = max((lugares[zona][x] for x in destinos), key=lambda par: (par[0], par[1] == "p", par[1], par[2]))
    return out


def fechas_de_premios(db: Session, uid: int) -> dict[tuple[str, str], date]:
    """{(zone, prize key): the day the person earned it} (see `_fechas_y_origenes`). Two queries."""
    return {k: par[0] for k, par in _fechas_y_origenes(db, uid).items()}


def origenes_de_premios(db: Session, uid: int) -> dict[tuple[str, str], str]:
    """{(zone, prize key): «p» or «g<id>»}: the trip whose point or arrival unlocked each prize the person qualifies for."""
    return {k: par[1] for k, par in _fechas_y_origenes(db, uid).items()}


def viajes_sin_km(db: Session, uid: int) -> set[tuple[int, str]]:
    """{(group id, route id)} of the group trips where the person has their own tramo but put in 0 km (THEIR km, not the group's; per trip: the
    route, any direction). What that trip gave is not celebrated by them (a member who walked nothing still keeps the stamp and the places, but
    the festejo is for who earned them); walking later in another trip does not forgive it. Fresh, not from the receipts."""
    total: dict[tuple[int, str], float] = {}
    for _, _, gid, km, ruta in _calcular(db, uid, True):
        if gid is not None:
            llave = (gid, datos_viaje.ruta_base(ruta))
            total[llave] = total.get(llave, 0.0) + km
    return {k for k, km in total.items() if km <= 0.0}


def silenciados(db: Session, uid: int) -> tuple[set[tuple[str, str]], set[tuple[str, str]]]:
    """(prizes, places) the person does not celebrate: {(zone, prize key)} and {(zone, place id)} that came from a group trip where they put in
    0 km. Their personal ones, and those of other trips where they did put km in, are never here."""
    mudos = {(f"g{g}", ruta) for g, ruta in viajes_sin_km(db, uid)}
    if not mudos:
        return set(), set()
    prizes = {k for k, par in _fechas_y_origenes(db, uid).items() if (par[1], par[2]) in mudos}
    primeros: dict[tuple[str, str], tuple] = {}
    for pais, lugar, clave, fecha, ruta in db.execute(sa.select(PasoLugar.pais, PasoLugar.lugar, PasoLugar.clave, PasoLugar.fecha, PasoLugar.ruta)
                                                      .where(PasoLugar.usuario_id == uid)):
        par = (fecha, clave, datos_viaje.ruta_base(ruta))
        primeros[(pais, lugar)] = _antes(par, primeros[(pais, lugar)]) if (pais, lugar) in primeros else par
    return prizes, {k for k, (_, clave, ruta) in primeros.items() if (clave, ruta) in mudos}


def alcanzados(db: Session, uid: int, zona: str) -> set:
    """Ids of the places of the zone the person reached, personal or group."""
    return _alcanzados_todas(db, uid).get(zona, set())


def puntos_por_zona(db: Session, uid: int) -> dict[str, int]:
    """{zone: new points of the person}: region = distinct route ids finished (a `<id>__caminata` stamp counts as `<id>`; stamps with `idas` >= 1 in any source: personal, group or «de paso»; the
    same route counts once); camino and any other type = places of the zone's `puntos` reached (`alcanzados`). Two queries."""
    vistos = _alcanzados_todas(db, uid)
    rutas: dict[str, set] = {}
    for pais, ruta in db.execute(sa.select(Sello.pais, Sello.ruta).where(Sello.usuario_id == uid, Sello.idas >= 1)):
        rutas.setdefault(pais, set()).add(datos_viaje.ruta_base(ruta))   # walked and run = one point
    out = {}
    for z in zonas():
        d = datos_viaje.cargar(z)
        out[z] = len(rutas.get(z, ())) if d["tipo"] == "region" else len(set(d["puntos"]) & vistos.get(z, set()))
    return out


def puntos_de(db: Session, uid: int, zona: str) -> int:
    """Number of new points of the person in the zone (see `puntos_por_zona`)."""
    return puntos_por_zona(db, uid).get(zona, 0)


def calificados(db: Session, uid: int) -> dict[str, list[str]]:
    """{zone: [claves]} the person qualifies for now (point prizes and gold), without writing anything."""
    puntos, vistos = puntos_por_zona(db, uid), _alcanzados_todas(db, uid)
    return {z: motor.debidos(z, puntos[z]) + (["oro"] if motor.sello_oro(z, vistos.get(z, ())) else []) for z in zonas()}


def ganados_de(db: Session, uid: int, zona: str) -> dict[str, Premio]:
    """{clave: Premio} stored for the person in the zone."""
    return {p.clave: p for p in db.scalars(sa.select(Premio).where(Premio.usuario_id == uid, Premio.zona == zona, Premio.clave.in_(CLAVES_TODAS)))}


def mascotas_de(db: Session, uids, zona: str | None) -> dict[int, str]:
    """{uid: pet id} chosen in `zona` by each of `uids` (only people who chose; absent otherwise). One query for everybody; no zone or nobody, no query."""
    uids = sorted(set(uids))
    if zona is None or not uids:
        return {}
    filas = db.execute(sa.select(Premio.usuario_id, Premio.eleccion).where(Premio.usuario_id.in_(uids), Premio.zona == zona, Premio.clave == "mascota",
                                                                          Premio.eleccion.is_not(None)))
    return {uid: pet for uid, pet in filas if zona in motor.MASCOTAS and pet in motor.MASCOTAS[zona]}


def bailes_de(db: Session, uids, zona: str | None) -> dict[int, int]:
    """{uid: level 1..3} of the dance each of `uids` dances in `zona`: the chosen one if it was won, else the highest won (absent if none won).
    Two queries for everybody (prizes and choices); no zone or nobody, no query."""
    uids = sorted(set(uids))
    if zona is None or not uids:
        return {}
    ganados: dict[int, set[int]] = {}
    for uid, clave in db.execute(sa.select(Premio.usuario_id, Premio.clave).where(Premio.usuario_id.in_(uids), Premio.zona == zona,
                                                                                  Premio.clave.in_(("baile1", "baile2", "baile3")))):
        ganados.setdefault(uid, set()).add(int(clave[-1]))
    puestos = {uid: cosa for uid, cosa in db.execute(sa.select(VestuarioPuesto.usuario_id, VestuarioPuesto.cosa).where(
        VestuarioPuesto.usuario_id.in_(list(ganados)), VestuarioPuesto.zona == zona, VestuarioPuesto.ranura == RANURA_BAILE))} if ganados else {}
    out = {}
    for uid, niveles in ganados.items():
        elegido = int(puestos[uid][-1]) if puestos.get(uid) in ("baile1", "baile2", "baile3") else None
        out[uid] = elegido if elegido in niveles else max(niveles)
    return out


def _insertar(db: Session, uid: int, zona: str, clave: str, hoy: date, avisado: bool) -> Premio | None:
    """One row in a savepoint; None if another request inserted it first."""
    try:
        with db.begin_nested():
            p = Premio(usuario_id=uid, zona=zona, clave=clave, fecha=hoy, avisado=avisado)
            db.add(p)
        return p
    except IntegrityError:
        return None


def revisar(db: Session, uid: int, hoy: date) -> list[Premio]:
    """Stores the prizes the person now qualifies for and has not got (never deletes) and returns the new ones. Does not commit.
    Silent backfill on the person's first revision (see the module docstring)."""
    ya = set(db.execute(sa.select(Premio.zona, Premio.clave).where(Premio.usuario_id == uid)).all())
    primera = (MARCA_ZONA, MARCA_CLAVE) not in ya
    nuevos = []
    ganadas = fechas_de_premios(db, uid)   # a prize is dated the day it was earned, not the day somebody noticed (the silent backfill keeps `hoy`)
    for zona, claves in calificados(db, uid).items():
        for clave in claves:
            fecha = hoy if primera else min(ganadas.get((zona, clave), hoy), hoy)
            if (zona, clave) not in ya and (p := _insertar(db, uid, zona, clave, fecha, avisado=primera)) is not None:
                nuevos.append(p)
    if primera:
        _insertar(db, uid, MARCA_ZONA, MARCA_CLAVE, hoy, avisado=True)
    return nuevos


def avisar(db: Session, uid: int) -> int:
    """B7: one automatic group-chat notice per prize not yet handled (`avisado=False`), then marks it handled (also when there is nobody to tell:
    not sharing, no groups or all paused). The notice goes only to the group whose trip gave the prize (`origenes_de_premios`); a prize
    earned on the person's own trip is announced in no chat. Silent backfill rows are born handled. The chat id `u<id>:premio:<zone>:<clave>` never repeats.
    Commits; never raises. Returns how many notices were written."""
    from . import chat   # inside: chat -> avisos -> premios
    try:
        pendientes = db.scalars(sa.select(Premio).where(Premio.usuario_id == uid, Premio.avisado.is_(False), Premio.clave.in_(CLAVES_TODAS),
                                                       Premio.zona != MARCA_ZONA).order_by(Premio.id)).all()
        n = 0
        mudos = silenciados(db, uid)[0] if pendientes else set()   # won through a group trip where they put in 0 km: not announced
        origenes = origenes_de_premios(db, uid) if pendientes else {}   # «g<id>» = earned through that group's trip, «p» = personal
        ocultas = viajes_en_orden.zonas_ocultas(db, uid) if pendientes else ()
        for p in pendientes:
            if p.zona in ocultas:   # an ordered trip with the switch off: nothing is said, and it stays pending until the switch is on
                continue
            dato = {"tipo": "premio", "zona": p.zona, "clave": p.clave, "url": f"/#juntos/persona/{uid}"}
            if (p.zona, p.clave) in mudos and p.clave in ("mascota", "oro", *motor.ROPA):   # dances are hidden when rendering
                p.avisado = True
                continue
            origen = origenes.get((p.zona, p.clave), "p")
            if origen.startswith("g") and origen[1:].isdigit():   # only the group whose trip gave it; a personal prize is in no chat
                n += chat.auto(db, uid, [int(origen[1:])], dato, f"u{uid}:premio:{p.zona}:{p.clave}")
            p.avisado = True
        db.commit()
        return n
    except Exception:   # noqa: BLE001 - notices never break a save
        log.exception("premios: avisos de %s", uid)
        db.rollback()
        return 0


def revisar_tras_actividad(db: Session, usuario_id: int, hoy: date) -> None:
    """Called where a saved activity revises the viajes (`avisos.avisar_actividad`): revises the person and every member of their groups
    that have a viaje (their km count for all of them). Commits; a failure only logs and never reaches the caller."""
    try:
        grupos = sa.select(MiembroGrupo.grupo_id).where(MiembroGrupo.usuario_id == usuario_id)
        otros = db.scalars(sa.select(MiembroGrupo.usuario_id).join(Viaje, Viaje.grupo_id == MiembroGrupo.grupo_id).where(
            MiembroGrupo.grupo_id.in_(grupos))).all()
        for uid in sorted({usuario_id, *otros}):
            revisar(db, uid, hoy)
        db.commit()
        for uid in sorted({usuario_id, *otros}):
            avisar(db, uid)
    except Exception:   # noqa: BLE001 - prizes never break a save
        log.exception("premios: revisión de %s", usuario_id)
        db.rollback()


def estrenar(db: Session, uids, hoy: date) -> None:
    """First receipts + revision of each of `uids` without the «recibos» mark (silent for those without the «inicio» mark, see `revisar`). Without it, a group member who has not saved an activity or opened
    Mi monito since the launch shows no dance even with many km. One query when everybody already has the mark. Commits; never raises."""
    uids = sorted(set(uids))
    if not uids:
        return
    try:
        ya = set(db.scalars(sa.select(Premio.usuario_id).where(Premio.usuario_id.in_(uids), Premio.zona == MARCA_ZONA, Premio.clave == MARCA_RECIBOS)))
        faltan = [u for u in uids if u not in ya]
        for uid in faltan:
            revisar(db, uid, hoy)
            _insertar(db, uid, MARCA_ZONA, MARCA_RECIBOS, hoy, avisado=True)
        if faltan:
            db.commit()
    except Exception:   # noqa: BLE001 - prizes never break a page
        log.exception("premios: estreno de %s", uids)
        db.rollback()


GLOBITO_DIAS = 2   # a prize is «new» for the day it is won and the next


def textos(zona: str, clave: str, elegida: bool, idioma: str) -> tuple[str, str]:
    """(titulo, dato) of a prize in a zone, as the globito and the arrival card say it. `elegida`: the pet was already chosen."""
    corto = datos_viaje.cargar(zona, idioma)["corto"]
    if clave == "oro":
        return i18n.t("viaje.premio_oro", idioma, zona=corto), i18n.t("viaje.premio_oro_x", idioma)
    if clave == "mascota":
        return i18n.t("viaje.premio_mascota", idioma, zona=corto), i18n.t("viaje.premio_mascota_hecha" if elegida else "viaje.premio_mascota_x", idioma)
    if clave in motor.ROPA:   # a piece of clothing won by number of stamps (an ordered trip)
        cosa = i18n.t(f"viaje.cosa.{motor.COSA_DE_ROPA[zona][clave]}", idioma)
        return i18n.t("viaje.premio_ropa", idioma, cosa=cosa), i18n.t("viaje.premio_ropa_x", idioma)
    return (i18n.t("viaje.premio_baile", idioma, baile=i18n.t(f"monito.baile.{zona}", idioma, n=clave[-1])), i18n.t("viaje.premio_baile_x", idioma))


DIAS_AUSENTE = 1   # `recientes`: a prize is celebrated by itself only if won today or yesterday; older ones are never replayed (not even on a new phone)


def cuando_de(fecha: date, hoy: date, idioma: str) -> str | None:
    """«el 15 de enero» / «on January 15» for something earned on an earlier day than `hoy`; None for today (nothing to say)."""
    if fecha >= hoy:
        return None
    mes = i18n.t("motor.meses_largos", idioma).split(",")[fecha.month - 1]
    return i18n.t("motor.el_dia", idioma, d=fecha.day, mes=mes)


def recientes(db: Session, uid: int, hoy: date, idioma: str, dias: int = DIAS_AUSENTE, filas: list | None = None) -> list[dict]:
    """Every prize won in the last `dias` days (never the silent backfill), most important first (gold, pet, dances high to low), each in the shape
    of `globito`: [{cosa «premio_<zona>_<clave>», titulo, dato, zona}]. «While you were away»: the phone celebrates the ones it has not seen.
    `filas`: all the person's `Premio` rows when the caller already read them (one query for the whole data.json)."""
    from datetime import timedelta
    if filas is None:
        filas = todos(db, uid)
    ocultas = viajes_en_orden.zonas_ocultas(db, uid)
    filas = [p for p in filas if p.fecha >= hoy - timedelta(days=dias) or (p.zona, p.clave) == (MARCA_ZONA, MARCA_CLAVE)]
    marca = next((p.fecha for p in filas if (p.zona, p.clave) == (MARCA_ZONA, MARCA_CLAVE)), None)
    orden = {c: i for i, c in enumerate(CLAVES_TODAS)}
    ganados = [p for p in filas if p.zona in zonas() and p.zona not in ocultas and p.clave in orden and p.fecha != marca
               and p.fecha >= hoy - timedelta(days=dias)]
    ganados.sort(key=lambda q: (q.fecha, orden[q.clave]), reverse=True)
    salida = []
    for p in ganados:
        titulo, dato = textos(p.zona, p.clave, p.eleccion is not None, idioma)
        cuando = cuando_de(p.fecha, hoy, idioma)
        salida.append({"cosa": f"premio_{p.zona}_{p.clave}", "titulo": titulo, "dato": dato, "zona": p.zona, **({"cuando": cuando} if cuando else {})})
    return salida


def todos(db: Session, uid: int) -> list:
    """Every `Premio` row of the person (a handful: five per zone at most)."""
    return list(db.scalars(sa.select(Premio).where(Premio.usuario_id == uid)).all())


def globito(db: Session, uid: int, hoy: date, idioma: str) -> dict | None:
    """The own globito of a freshly won prize, in the shape of Hoy's `paso`: {cosa «premio_<zona>_<clave>» (the seen-key), titulo, dato, zona} or None.
    New = won in the last `GLOBITO_DIAS` days of the person's local date, never the silent backfill (rows born with the person's first revision,
    same day as the «inicio» mark). The most recent one; between prizes of one day the highest (gold, pet, dance 3...)."""
    from datetime import timedelta
    filas = db.scalars(sa.select(Premio).where(Premio.usuario_id == uid, Premio.fecha >= hoy - timedelta(days=GLOBITO_DIAS - 1))).all()
    marca = next((p.fecha for p in filas if (p.zona, p.clave) == (MARCA_ZONA, MARCA_CLAVE)), None)
    orden = {c: i for i, c in enumerate(CLAVES_TODAS)}
    ocultas = viajes_en_orden.zonas_ocultas(db, uid)
    ganados = [p for p in filas if p.zona in zonas() and p.zona not in ocultas and p.clave in orden and p.fecha != marca]
    if not ganados:
        return None
    p = max(ganados, key=lambda q: (q.fecha, orden[q.clave]))
    titulo, dato = textos(p.zona, p.clave, p.eleccion is not None, idioma)
    return {"cosa": f"premio_{p.zona}_{p.clave}", "titulo": titulo, "dato": dato, "zona": p.zona}


def reporte(db: Session) -> str:
    """Anonymous table for `web.cli premios-reporte`: per zone, how many people reach each prize with their current points. Writes nothing."""
    cuentas: dict[str, dict[str, int]] = {z: dict.fromkeys(CLAVES_TODAS, 0) for z in zonas()}
    personas = db.scalars(sa.select(Usuario.id).where(Usuario.borrado.is_(None), Usuario.correo.notlike("%.test"))).all()   # test and demo accounts do not count
    for uid in personas:
        for zona, claves in calificados(db, uid).items():
            for c in claves:
                cuentas[zona][c] += 1
    columnas = motor.CLAVES + ("oro",) + motor.ROPA
    filas = [f"{'zona':<18}" + "".join(f"{c:>9}" for c in columnas)]
    filas += [f"{z:<18}" + "".join(f"{n[c]:>9}" for c in columnas) for z, n in cuentas.items()]
    return "\n".join([*filas, f"personas: {len(personas)}"])
