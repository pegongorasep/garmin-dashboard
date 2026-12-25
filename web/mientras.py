"""`ui.mientras`: the «Mientras no estabas» card of Hoy. What the person earned AFTER their previous visit and that is older than the festejo
window (`premios.DIAS_AUSENTE`: today and yesterday play by themselves) would never be told otherwise. Python decides the rows (plain text, newest
first, `MAXIMO` rows and «y N más»); the site paints them and «Ocultar» (`/avisos/ocultar`, fingerprint = the listed things) hides them.
The previous visit is the latest day before today with an `abrir` count in `uso_diario`: the next day's visit moves it forward, so the same
things never show twice. No visit on record: no card. Never breaks the data.json."""
import hashlib
import logging
from datetime import date, timedelta

import sqlalchemy as sa
from sqlalchemy.orm import Session

import viaje as datos_viaje
from dashboard import i18n

from . import premios
from .modelos import Premio, Sello, UsoDiario

log = logging.getLogger("ahi.mientras")

MAXIMO = 5
HREF = "#viaje/mio/pasaporte"
ID_AVISO = "mientras"
ATRAS_MAX = 60   # never reach further back than this many days, whatever the last visit says


def visita_anterior(db: Session, uid: int, hoy: date) -> date | None:
    """The latest day before `hoy` the person opened the app (None: no record)."""
    return db.scalar(sa.select(sa.func.max(UsoDiario.dia)).where(UsoDiario.usuario_id == uid, UsoDiario.evento == "abrir", UsoDiario.dia < hoy))


def cuando(fecha: date, idioma: str) -> str:
    """«vie 19 mar» / «Fri Mar 19»."""
    dias, meses = i18n.t("motor.dias_cortos", idioma).split(","), i18n.t("motor.meses_cortos", idioma).split(",")
    return i18n.t("mientras.cuando", idioma, dia=dias[fecha.weekday()], d=fecha.day, mes=meses[fecha.month - 1])


def _nombre_ruta(pais: str, ruta: str, grupo: bool, idioma: str) -> str | None:
    r = datos_viaje.ruta_de(pais, ruta, grupo=grupo, idioma=idioma) or datos_viaje.ruta_de(pais, ruta, grupo=not grupo, idioma=idioma)
    return r["nombre"] if r else None


def _filas(db: Session, uid: int, desde: date, hasta: date, idioma: str) -> list[tuple[date, int, str]]:
    """[(day, order, text)] of everything earned with `desde` <= day <= `hasta`: arrivals, stamps won in passing, prizes."""
    out: list[tuple[date, int, str]] = []
    dia = sa.func.coalesce(Sello.ultima, Sello.fecha)
    sellos = db.scalars(sa.select(Sello).where(Sello.usuario_id == uid, dia >= desde, dia <= hasta)).all()
    mudos = premios.viajes_sin_km(db, uid) if any(s.clave != "p" for s in sellos) else set()
    for s in sellos:
        grupo = s.clave != "p"
        if grupo and (int(s.clave[1:]), datos_viaje.ruta_base(s.ruta)) in mudos:
            continue   # a member who put in 0 km does not celebrate that trip
        nombre = _nombre_ruta(s.pais, s.ruta, grupo, idioma)
        if nombre is None:
            continue
        d = s.ultima or s.fecha
        cuando_ = cuando(d, idioma)
        if s.de_paso:
            out.append((d, 1, i18n.t("mientras.sello_nuevo", idioma, ruta=nombre, cuando=cuando_)))
        elif grupo:
            out.append((d, 0, i18n.t("mientras.grupo_llego", idioma, grupo=s.grupo_nombre or "", ruta=nombre, cuando=cuando_).replace("  ", " ").strip()))
        else:
            out.append((d, 0, i18n.t("mientras.llegaste", idioma, ruta=nombre, cuando=cuando_)))
    filas = db.scalars(sa.select(Premio).where(Premio.usuario_id == uid, Premio.fecha >= desde, Premio.fecha <= hasta)).all()
    marca = next((p.fecha for p in db.scalars(sa.select(Premio).where(Premio.usuario_id == uid, Premio.zona == premios.MARCA_ZONA,
                                                                        Premio.clave == premios.MARCA_CLAVE))), None)
    callados = premios.silenciados(db, uid)[0] if filas else set()
    for p in filas:
        if p.zona not in datos_viaje.PAISES or p.clave not in premios.CLAVES_TODAS or p.fecha == marca or (p.zona, p.clave) in callados:
            continue
        titulo = premios.textos(p.zona, p.clave, p.eleccion is not None, idioma)[0]
        nombre = titulo.strip("¡!")   # the festejo title is an exclamation; a row is plain text
        clave = "mientras.premio" if nombre.lower().startswith(("ganaste", "you won", "you earned")) else "mientras.ganaste"   # never «Ganaste: Ganaste…»
        out.append((p.fecha, 2, i18n.t(clave, idioma, nombre=nombre, cuando=cuando(p.fecha, idioma))))
    return out


def de(db: Session, uid: int, hoy: date, idioma: str) -> dict | None:
    """{titulo, filas: [text, up to MAXIMO], mas: «y 3 más» | None, href, huella} or None. `huella` = what the rows are made of (the fingerprint
    for «Ocultar»; it never reaches the site as such: `calculo` puts it in `ui.avisos`)."""
    try:
        anterior = visita_anterior(db, uid, hoy)
        if anterior is None:
            return None
        desde = max(anterior + timedelta(days=1), hoy - timedelta(days=ATRAS_MAX))
        hasta = hoy - timedelta(days=premios.DIAS_AUSENTE + 1)   # newer than this plays by itself
        if desde > hasta:
            return None
        todas = sorted(_filas(db, uid, desde, hasta, idioma), key=lambda x: (x[0], -x[1]), reverse=True)
        if not todas:
            return None
        textos = [t for _, _, t in todas]
        extra = len(textos) - MAXIMO
        huella = hashlib.sha1("|".join(textos).encode()).hexdigest()[:16]
        return {"titulo": i18n.t("mientras.titulo", idioma), "filas": textos[:MAXIMO],
                "mas": i18n.t("viaje.novedades_mas", idioma, n=extra) if extra > 0 else None, "href": HREF, "huella": huella}
    except Exception:   # noqa: BLE001 - Hoy works without this card
        log.exception("ui.mientras de usuario %s", uid)
        db.rollback()
        return None
