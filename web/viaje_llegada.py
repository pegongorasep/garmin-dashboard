"""The arrival celebration (docs/PLAN_LLEGADA.md): which arrival of a person is «new» (the latest real arrival of one of their stamps, within
`DIAS_NUEVA` days) and what it won. Python decides; the site only paints it and remembers what this phone has seen. Same for the personal
viaje (`ui.viaje.llegada`) and for each group card (`ui.viajes_grupo[i].llegada`). Nothing here reaches the data.json with a date or a place id."""
from datetime import date, timedelta
from types import SimpleNamespace

import sqlalchemy as sa
from sqlalchemy.orm import Session

import viaje as datos_viaje
from dashboard import i18n

from viaje import orden

from . import premios, viaje_niveles, viajes_en_orden
from .modelos import Grupo, Premio, Sello, Usuario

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


def _desbloqueo(db: Session, uid: int, clave: str, ruta_id: str, pais: str, idioma: str) -> list[dict]:
    """The row «You unlocked: X and Y» when this arrival opened levels (the routes of that zone at those levels), as one more prize row so the
    phone paints it with the arrival: `[{clave, titulo, href}]` or nothing."""
    grupo = clave != "p"
    niveles_ = viaje_niveles.recien_abiertos(db, ruta_id, uid=uid, grupo_id=int(clave[1:]) if grupo else None)
    if not niveles_:
        return []
    zona = datos_viaje.cargar(pais, idioma)
    nombres = [r["nombre"] for r in sorted(zona["grupo" if grupo else "rutas"], key=lambda r: r.get("nivel") or 0) if r.get("nivel") in niveles_]
    if not nombres:
        return []
    lista = ", ".join(nombres[:-1]) + (f" {i18n.t('viaje.y', idioma)} " if len(nombres) > 1 else "") + nombres[-1]
    return [{"clave": f"abre_{ruta_id}", "titulo": i18n.t("viaje.g_desbloqueo" if grupo else "viaje.desbloqueo", idioma, rutas=lista),
             "href": f"#juntos/{clave[1:]}/viaje" if grupo else "#viaje/mio"}]


def de(db: Session, usuario_id: int, clave: str, hoy: date, idioma: str = "es") -> dict | None:
    """The new arrival of the person in `clave` («p» or «g<id>»): {id, ruta, ruta_id, sentido, veces, sello (what VIAJE.sello paints, without date),
    href_pasaporte, premios: [{clave, titulo, href}]} or None when the latest real arrival is older than `DIAS_NUEVA` days (or there is none)."""
    from . import viaje as web_viaje   # lazy: web.viaje imports the estado modules that import this one
    dia = sa.func.coalesce(Sello.ultima, Sello.fecha)
    donde = [Sello.usuario_id == usuario_id, Sello.clave == clave, Sello.de_paso.is_not(True), dia >= hoy - timedelta(days=DIAS_NUEVA)]
    fila = db.scalar(sa.select(Sello).where(*donde).order_by(dia.desc(), Sello.id.desc()))
    if fila is not None and fila.pais in orden.TRIPS and not (viajes_en_orden.persona_lo_tiene(db.get(Usuario, usuario_id)) if clave == "p"
                                                                else viajes_en_orden.grupo_lo_tiene(db.get(Grupo, int(clave[1:])))):
        # ordered trips are invisible without the switch: the latest arrival of the trips of today
        fila = db.scalar(sa.select(Sello).where(*donde, Sello.pais.notin_(orden.TRIPS)).order_by(dia.desc(), Sello.id.desc()))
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
    en_orden = {"escena": f"llegada-{ruta['paradas'][-1]['id']}"} if fila.pais in orden.TRIPS else {}   # the scene of the place it reaches (an ordered trip)
    etapas = orden.load(fila.pais)["stages"] if fila.pais in orden.TRIPS else []
    if any(e["goal"] for e in etapas if e["id"] == datos_viaje.ruta_base(fila.ruta)):
        # the arrival at a goal is the big festejo and leads to the two choices (follow on / another trip), which wait on the trip page
        en_orden = {**en_orden, "meta": True, "href_viaje": "#viaje/mio" if clave == "p" else f"#juntos/{clave[1:]}/viaje"}
        if etapas[-1]["id"] == datos_viaje.ruta_base(fila.ruta):
            en_orden["fin"] = True   # the last goal of the trip: there is no next goal, only another trip or another lap
    return {**en_orden, "id": id_de(clave, fila.ruta, sentido, veces), "ruta": ruta["nombre"], "ruta_id": fila.ruta, "sentido": sentido, "veces": veces, "sello": sello,
            "href_pasaporte": HREF_PASAPORTE, "premios": [*_premios(db, usuario_id, fila.pais, fila.ultima or fila.fecha, idioma),
                                                                                                    *_desbloqueo(db, usuario_id, clave, fila.ruta, fila.pais, idioma)]}
