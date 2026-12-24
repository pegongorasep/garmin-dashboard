"""The arrival celebration (docs/PLAN_LLEGADA.md): which arrival of a person is «new» (the latest real arrival of one of their stamps, within
`DIAS_NUEVA` days) and what it won. Python decides; the site only paints it and remembers what this phone has seen. Same for the personal
viaje (`ui.viaje.llegada`) and for each group card (`ui.viajes_grupo[i].llegada`). Nothing here reaches the data.json with a date or a place id."""
from datetime import date, timedelta
from types import SimpleNamespace

import sqlalchemy as sa
from sqlalchemy.orm import Session

import viaje as datos_viaje

from . import premios
from .modelos import Premio, Sello

DIAS_NUEVA = 1   # an arrival is celebrated by itself only on the day it happens or the next (local dates); older ones stay in the passport
HREF_PASAPORTE = "#viaje/mio/pasaporte"   # the group stamps live in the same passport


def es_reciente(dia: date, hoy: date) -> bool:
    """True when something earned on `dia` may still be celebrated by itself (today or yesterday, local dates; never a future day)."""
    return 0 <= (hoy - dia).days <= DIAS_NUEVA


def id_de(clave: str, ruta: str, sentido: str, veces: int) -> str:
    """Stable id of one arrival (not of a route): `<p|g<group id>>-<route>-<direction>-<times>`; repeating a route makes a new one."""
    return f"{clave}-{ruta}-{sentido}-{veces}"


def _premios(db: Session, uid: int, zona: str, dia: date, idioma: str) -> list[dict]:
    """The prizes of `zona` won the day of the arrival (or the next: the revision may run when the activity syncs), never the silent backfill."""
    filas = db.scalars(sa.select(Premio).where(Premio.usuario_id == uid, Premio.fecha >= dia, Premio.fecha <= dia + timedelta(days=1))).all()
    marca = next((p.fecha for p in filas if (p.zona, p.clave) == (premios.MARCA_ZONA, premios.MARCA_CLAVE)), None)
    orden = {c: i for i, c in enumerate(premios.CLAVES_TODAS)}
    ganados = sorted((p for p in filas if p.zona == zona and p.clave in orden and p.fecha != marca), key=lambda p: orden[p.clave])
    return [{"clave": p.clave, "titulo": premios.textos(zona, p.clave, p.eleccion is not None, idioma)[0], "href": f"#monito/{zona}"} for p in ganados]


def de(db: Session, usuario_id: int, clave: str, hoy: date, idioma: str = "es") -> dict | None:
    """The new arrival of the person in `clave` («p» or «g<id>»): {id, ruta, ruta_id, sentido, veces, sello (what VIAJE.sello paints, without date),
    href_pasaporte, premios: [{clave, titulo, href}]} or None when the latest real arrival is older than `DIAS_NUEVA` days (or there is none)."""
    from . import viaje as web_viaje   # lazy: web.viaje imports the estado modules that import this one
    dia = sa.func.coalesce(Sello.ultima, Sello.fecha)
    fila = db.scalar(sa.select(Sello).where(Sello.usuario_id == usuario_id, Sello.clave == clave, Sello.de_paso.is_not(True),
                                            dia >= hoy - timedelta(days=DIAS_NUEVA)).order_by(dia.desc(), Sello.id.desc()))
    if fila is None:
        return None
    grupo = clave != "p"
    ruta = (datos_viaje.ruta_de(fila.pais, fila.ruta, grupo=True, idioma=idioma) if grupo else None) or datos_viaje.ruta_de(fila.pais, fila.ruta, idioma=idioma)   # a group may pick both
    if ruta is None:
        return None
    sentido = fila.ultimo_sentido or ("regreso" if fila.idas == 0 and fila.regresos > 0 else "ida")
    veces = fila.regresos if sentido == "regreso" else fila.idas
    pais = datos_viaje.cargar(fila.pais, idioma)
    yo = SimpleNamespace(state=SimpleNamespace(idioma=idioma))   # `viaje._sello` only reads the language of the request
    sello = {**web_viaje._sello(yo, pais, ruta, fila.ruta, fila, hoy, grupo=grupo, con_regreso=True), "fecha": "", "detalle": ""}   # no dates in the data.json
    return {"id": id_de(clave, fila.ruta, sentido, veces), "ruta": ruta["nombre"], "ruta_id": fila.ruta, "sentido": sentido, "veces": veces, "sello": sello,
            "href_pasaporte": HREF_PASAPORTE, "premios": _premios(db, usuario_id, fila.pais, fila.ultima or fila.fecha, idioma)}
