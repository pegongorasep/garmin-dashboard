"""Tu viaje (V2): `GET /api/viaje`, `POST /api/viaje/elegir` y `POST /api/viaje/abandonar`. Solo la propia persona: no hay ruta `/a/<id>/...` (ni el coach ni el grupo
lo ven). La respuesta sale de una lista blanca de claves y nunca trae actividades, fechas de corridas ni ids (el único es el de la
dirección de tu propia foto, `foto`, la cara del corredor); Python decide estado y textos."""
import re
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import viaje as datos_viaje
from dashboard import etapas, i18n
from dashboard import vestuario as vestuario_motor
from dashboard import viaje as v

from .atleta import crudo_de
from . import hora
from dashboard import premios as motor_premios
from viaje import orden
from . import perfil, premios, tubo, vestuario, viaje_estado, viaje_etapas, viaje_km, sello_marca, viaje_largo, viaje_llegada, viaje_niveles
from .deps import actual, formulario, get_db
from .moderation.hidden import hidden_for
from .modelos import AvisoOculto, Grupo, MiembroGrupo, PasoLugar, Premio, Sello, Usuario, Viaje, ViajeTramo

router = APIRouter()

SEMANAS_META = 6   # la ruta recomendada es la que tomaría cerca de 6 semanas
_SIN_CACHE = {"Cache-Control": "no-store"}


CASI_TERMINADA = 0.9   # «Casi terminada con lo que traes»: from 90 % of the route (it said so from 50 %: 132 of 240 km was not «almost»)


def _t(request: Request, clave: str, **vars) -> str:
    """A catalog text for the viewer: the km in `vars` come out in the viewer's unit (`request.state.unidad`, set by `actual`)."""
    unidad = getattr(request.state, "unidad", None)
    if unidad == "mi" and clave.endswith("ruta_guardada"):
        clave += "_mi"   # «desde el km 20» has no mile twin: «desde los 12.4 mi»
    with i18n.usar_unidad(unidad):
        return i18n.t(clave, request.state.idioma, **vars)


def _num(x: float) -> str:
    """Km para un texto: sin decimales si es entero."""
    return str(int(x)) if float(x).is_integer() else f"{x:.1f}"


def _duracion(request: Request, km: float, ritmo: float) -> str:
    """«unas 6 semanas»: cuánto tomaría `km` al ritmo semanal de la persona. Vacío sin ritmo (la ranura se reserva en el JS)."""
    if ritmo <= 0:
        return ""
    s = km / ritmo
    if s < 1.5:
        return _t(request, "viaje.dur_1")
    if s < 7:
        return _t(request, "viaje.dur_semanas", n=round(s))
    return _t(request, "viaje.dur_meses", n=max(2, round(s / 4.3)))


def _reaction(place: dict) -> dict:
    """What a place does when tapped, only if it does something."""
    return {"reaccion": place["reaccion"]} if "reaccion" in place else {}


def _parada(p: dict) -> dict:
    return {"nombre": p["nombre"], "lon": p["lon"], "lat": p["lat"], "km": p["km"], "dibujo": p["dibujo"], **_reaction(p)}


def _ruta(r: dict) -> dict:
    return {"id": r["id"], "nombre": r["nombre"], "km": r["km"], "nivel": r.get("nivel"), "dato": r["dato"], "dibujo": r["paradas"][-1]["dibujo"],
            "paradas": [_parada(p) for p in r["paradas"]], "base": datos_viaje.ruta_base(r["id"]), "caminata": datos_viaje.es_caminata(r["id"])}


def version_de(ruta_id: str | None) -> str:
    """«caminar» para el id de una versión caminata, «correr» para cualquier otro."""
    return "caminar" if datos_viaje.es_caminata(ruta_id) else "correr"


def id_de_version(ruta_id: str, version: str) -> str:
    """The route id in the asked version (`correr` | `caminar`), from the id of either version."""
    base = datos_viaje.ruta_base(ruta_id)
    return base + datos_viaje.SUFIJO_CAMINATA if version == "caminar" else base


def version_pedida(form, ruta_id: str) -> str | None:
    """The version a POST asks for: `version` (`correr` | `caminar`, `correr` if missing) or, if the id is a walking one and no `version` came,
    `caminar`. None if the value is not valid."""
    crudo = str(form.get("version") or "")
    if not crudo:
        return version_de(ruta_id)
    return crudo if crudo in ("correr", "caminar") else None


def etiqueta_version(request: Request, ruta: dict | None) -> str:
    """The discreet line «<ruta> · versión caminata»; empty for the running version."""
    return _t(request, "viaje.version_caminata", ruta=ruta["nombre"]) if ruta and ruta.get("caminata") else ""


def gemelas(pais: dict) -> dict:
    """Every route of a country by id, both versions (group routes win over personal ones with the same id)."""
    todas = {}
    for clave in ("rutas", "rutas_caminata", "grupo", "grupo_caminata"):
        todas |= {r["id"]: r for r in pais.get(clave, [])}
    return todas


def _mapa(pais: dict) -> dict:
    return {"inicio": {k: pais["inicio"][k] for k in ("nombre", "nombre_en", "lon", "lat", "dibujo")} | _reaction(pais["inicio"]),   # sin el id del lugar
            "costa": pais["costa"], "agua": pais["agua"], "isla": pais["isla"], "deco": pais["deco"], "mar": pais["mar"]}


def _life(pais: dict, hoy: date) -> dict:
    """`mapa.vida` of the person's day and how many things there are to find (extras and reacting places); a country without `vida` sends
    neither key."""
    life = datos_viaje.vida_del_dia(pais, hoy)
    return {"vida": life, "vida_total": len(life) + len(pais["reacciones"])} if life else {}


def _add_life(pais: dict, rows: list, life: list) -> None:
    """To every view of every route row, which of `mapa.vida` its map shows (`vida`, and `vida_cerca` zoomed in), by direction."""
    for row in rows:
        by_direction = {s: v.life_on_map(pais["inicio"], row, life, s) for s in (v.SENTIDOS if row.get("sentidos") else [row["sentido"]])}
        row["vista"] |= by_direction[row["sentido"]]
        for s, view in (row.get("sentidos") or {}).items():
            view |= by_direction[s]


def _fecha(request: Request, d: date) -> str:
    """«28 nov 2026» / «Nov 28, 2026»: la fecha de un sello, ya escrita por Python."""
    meses = i18n.t("motor.meses_cortos", request.state.idioma).split(",")
    return _t(request, "viaje.fecha", d=d.day, m=meses[d.month - 1], a=d.year)


def _escenas(pais: dict, ruta: dict | None, inscrita: bool, terminada: bool, sentido: str = "ida") -> dict:
    """Las escenas que se pueden ver de una ruta en un sentido (`{salida?, llegada?}`): de una bloqueada no sale ni el id."""
    inicio = (ruta.get("salida") or pais["inicio"])["id"] if ruta else None   # a stage of an ordered trip starts where the previous one ended
    return v.escenas(inicio, ruta["paradas"][-1]["id"], inscrita, terminada, sentido) if ruta else {}


def _lado(pais: dict, ruta: dict, sentido: str) -> tuple[dict, dict]:
    """(país, ruta) como se leen en ese sentido: en el regreso la salida es el destino y la ruta lleva al inicio."""
    if sentido != "regreso":
        return pais, ruta
    salida, vuelve = v.al_reves(pais["inicio"], ruta)
    return {**pais, "inicio": salida}, vuelve


def _datos_lugares(request: Request, pais: dict, ruta: dict, km: float, sentido: str) -> list[dict]:
    """El globito de cada lugar del mapa al tocarlo, con los índices del trazo de ida (0 = inicio, i = `paradas[i-1]`, aun en el regreso):
    {dato?, nota?} ya escritos en el idioma de la petición («Aquí ganaste: <cosa>» si ya pasó; «Llegas en N km» si falta). Sin consultas."""
    total = ruta["km"]
    lugares = [(pais["inicio"], 0.0)] + [(p, p["km"]) for p in ruta["paradas"]]
    out = []
    for lugar, k in lugares:
        with i18n.usar_unidad(getattr(request.state, "unidad", None)):
            info = vestuario_motor.lugar_info(pais["pais"], lugar["id"], total - k if sentido == "regreso" else k, km, request.state.idioma, sentido)
        if "dato" not in info and "dato" in lugar:   # a place without a wardrobe fact (the start city) brings its own
            info["dato"] = lugar["dato"]
        out.append(info)
    return out


def _en_mapa(request: Request, pais: dict, ruta: dict, vista: dict, sentido: str) -> dict:
    """Lo que una vista personal agrega: su título y dónde va el corredor en el mapa (siempre sobre el trazo de ida)."""
    pos, mira = v.corredor(pais["inicio"], ruta, vista["km"], sentido)
    titulo = _t(request, "viaje.regreso_a", inicio=pais["inicio"]["nombre"]) if sentido == "regreso" else ruta["nombre"]
    return {**vista, "titulo": titulo, "pos": pos, "mira": mira, "nombres": v.nombres_visibles(ruta, vista["km"], sentido),
            "cerca": v.abre_cerca(pais["inicio"], ruta), "datos": _datos_lugares(request, pais, ruta, vista["km"], sentido)}


def _veces(request: Request, ruta: dict | None, pais: dict, idas: int, regresos: int) -> dict:
    """Lo que un sello ganado dice de las veces que se completó. Dorado: al menos una ida y un regreso (en grupo, quien entró después de la ida
    puede tener solo el regreso; las rutas de vuelta completa, que acaban donde empiezan, no tienen). `numero` (ida y regreso juntos si es dorado; si no, las idas) solo sale desde 2. `cuentas`: las veces, escritas."""
    completa = bool(ruta) and ruta["paradas"][-1]["id"] == pais["inicio"]["id"]
    dorado = idas >= 1 and regresos >= 1 and not completa
    numero = min(idas, regresos) if dorado else idas
    if completa:
        cuentas = _t(request, "viaje.sello_completada_una" if idas == 1 else "viaje.sello_completada", n=idas)
    elif regresos == 0:   # only the way there: «Hecha 3 veces» (nobody understood «3 idas · 0 vueltas»)
        cuentas = _t(request, "viaje.sello_hecha_una" if idas == 1 else "viaje.sello_hecha", n=idas)
    else:
        cuentas = _t(request, "viaje.sello_veces", idas=_t(request, "viaje.sello_ida" if idas == 1 else "viaje.sello_idas", n=idas),
                     vueltas=_t(request, "viaje.sello_vuelta" if regresos == 1 else "viaje.sello_vueltas", n=regresos))
    return {"idas": idas, "regresos": regresos, "dorado": dorado, "numero": numero if numero >= 2 else None, "cuentas": cuentas}


def _sello(request: Request, pais: dict, ruta: dict | None, ruta_id: str, fila: Sello | None, hoy: date, *, grupo: bool = False,
           inscrita: bool = False, con_regreso: bool = False, viste: dict | None = None, km_hecho: float | None = None,
           nombre_grupo: str | None = None) -> dict:
    """Un hueco del pasaporte. `ruta` es None si la ruta ya no está en el yaml (el sello se conserva igual, sin dibujo). Sin `fila`
    es un hueco pendiente: `candado` o, si ya se inscribió a la ruta, `en_camino`. La fecha sale formateada: solo la ve la propia persona."""
    nombre = ruta["nombre"] if ruta else ruta_id
    km = ruta["km"] if ruta else 0
    hecho = fila is not None
    if ruta and not grupo and pais["pais"] in orden.TRIPS:   # the catalogue has the team length; a stamp of one's own says what one person does
        km = etapas.stage_km(next(e["km"] for e in orden.load(pais["pais"])["stages"] if e["id"] == datos_viaje.ruta_base(ruta_id)), alone=True,
                             walking=datos_viaje.es_caminata(ruta_id))
        km = round(km) if km >= 10 else round(km, 1)
    if hecho and km_hecho:
        km = km_hecho   # a group stamp says the length of the trip the group really did (km per person x people), not the catalog route
    grupo_nombre = (nombre_grupo or fila.grupo_nombre or "") if fila is not None and grupo else ""   # the group's current name wins over the copy
    fecha = _fecha(request, fila.fecha) if hecho else ""
    if not hecho:
        detalle = _t(request, "viaje.sello_falta", ruta=nombre, km=_num(km))
    else:
        sufijo = "_grupo" if grupo else ""
        detalle = (_t(request, f"viaje.sello_hecho{sufijo}", ruta=nombre, km=_num(km), fecha=fecha, grupo=grupo_nombre) if km
                   else _t(request, f"viaje.sello_viejo{sufijo}", ruta=nombre, fecha=fecha, grupo=grupo_nombre))
    veces = (_veces(request, ruta, pais, fila.idas, fila.regresos) if fila is not None
             else {"idas": 0, "regresos": 0, "dorado": False, "numero": None, "cuentas": ""})
    return {"id": f"{pais['pais']}/{ruta_id}/{fila.clave if fila is not None else 'p'}", "ruta": ruta_id, "nombre": nombre,
            "estado": v.estado_hueco(inscrita, hecho), "escenas": _escenas(pais, ruta, inscrita, hecho),
            "escenas_regreso": _escenas(pais, ruta, con_regreso, veces["regresos"] >= 1, "regreso"),
            "inicio": {k: pais["inicio"][k] for k in ("nombre", "dibujo")},   # a dónde se llega en el regreso (para sus escenas)
            "dibujo": ruta["paradas"][-1]["dibujo"] if ruta else "", "km": km, "hecho": hecho, "fecha": fecha,
            "grupo": bool(grupo and hecho), "grupo_nombre": grupo_nombre, "detalle": detalle, **veces,
            **({"caminata": True, "version": _t(request, "viaje.sello_caminata")} if datos_viaje.es_caminata(ruta_id) else {}),
            **sello_marca.marca_de(pais, ruta_id), **_meta(request, ruta, hecho),
            "reciente": bool(hecho and not fila.de_paso and viaje_llegada.es_reciente(fila.ultima or fila.fecha, hoy)),
            "reciente_regreso": bool(hecho and not fila.de_paso and fila.ultimo_sentido == "regreso"
                                     and viaje_llegada.es_reciente(fila.ultima or fila.fecha, hoy)), "de_paso": bool(hecho and fila.de_paso),
            **({"monito": monito} if (monito := _monito(request, pais, ruta, (viste or {}).get(pais['pais'], []))) and (hecho or inscrita) else {})}


def _meta(request: Request, ruta: dict | None, hecho: bool) -> dict:
    """The stage of an ordered trip that ends a piece (a goal) has a bigger stamp with a gold edge (`meta`) and, once earned, the medal of its place:
    {meta, medalla {nombre, dibujo}}. Nothing for the routes of the other zones."""
    if ruta is None or ruta.get("orden") is None:
        return {}
    lugar = ruta["paradas"][-1]
    return {"meta": bool(ruta.get("meta")), **({"medalla": {"nombre": _t(request, "viaje.medalla_de", lugar=lugar["nombre"]), "dibujo": lugar["dibujo"]}}
                                               if ruta.get("meta") and hecho else {})}


def _monito(request: Request, pais: dict, ruta: dict | None, viste: list) -> dict | None:
    """El monito de arriba del panel de un sello, con lo que lleva puesto en la zona de esa hoja (`viste`, de `web/vestuario`). País normal: {titulo
    «Así ibas en <destino>», texto «N cosas puestas»?, viste}. Camino: {titulo, texto «N cosas», viste}. Nunca ids de lugar. None sin ruta."""
    if ruta is None:
        return None
    camino = datos_viaje.con_credencial(pais["pais"])
    titulo = _t(request, "viaje.mono_camino") if camino else _t(request, "viaje.mono_ibas", lugar=ruta["paradas"][-1]["nombre"])
    return {"titulo": titulo, "texto": _t(request, "viaje.mono_lleva", n=len(viste)) if viste else "", **({"viste": viste} if viste else {})}


def fechas_de_paso(db: Session, usuario: Usuario) -> dict:
    """{id de lugar: primera fecha} de todos los lugares que la persona ya cruzó (una consulta; quien la usa filtra lo que le toca)."""
    return dict(db.execute(select(PasoLugar.lugar, func.min(PasoLugar.fecha)).where(
        PasoLugar.usuario_id == usuario.id).group_by(PasoLugar.lugar)).all())


FIGURAS = {"catedral": "catedral", "torre": "torre", "faro": "torre", "iglesia": "cruz", "presa": "cruz",   # dibujo del lugar -> figura de su sello (si no, concha)
           "playa": "ola", "blowhole": "ola", "laguna": "ola", "pueblo": "casa", "clam": "almeja", "cirio": "cirio", "whale": "ballena",
           "metal_church": "torre", "mission": "mision", "farm_fields": "espiga", "sailboat": "vela", "sea_arch": "arco"}


GENERICAS = ("Ciudad", "Punta", "Santa", "Santo", "Puerto", "Cabo")   # first words that say nothing on a small stamp


def _corto(nombre: str) -> str:
    """El nombre en el sello de la credencial: «San Romao da Retorta» -> «San Romao», «Grandas de Salime» -> «Grandas»."""
    if len(nombre) <= 12:
        return nombre
    pal = [w for w in nombre.split() if w[:1].isupper()]
    if len(pal) > 1 and pal[0] in GENERICAS:   # «Santa Rosalía» -> «Rosalía»; two stamps never both say «Ciudad»
        pal = pal[1:]
    return " ".join(pal[:2] if len(pal[0]) <= 4 and len(pal) > 1 else pal[:1]) if pal else nombre


def _casillas(request: Request, lugares: list, fechas_: list) -> list[dict]:
    """The boxes of a stamp collection (the Camino's credential, the sticker album): one per place [(nombre, dibujo)], with its date if the person got
    there. {nombre, corto, fecha, dice, figura, tinta}; no place ids."""
    casillas = []
    for i, ((nombre, dibujo), f) in enumerate(zip(lugares, fechas_)):
        txt = _t(request, "viaje.fecha_corta", d=f.day, m=i18n.t("motor.meses_cortos", request.state.idioma).split(",")[f.month - 1]) if f else ""
        casillas.append({"nombre": nombre, "corto": _corto(nombre), "fecha": txt or None,
                         "dice": _t(request, "viaje.cred_si" if f else "viaje.cred_no", lugar=nombre, fecha=txt),
                         "figura": FIGURAS.get(dibujo, "concha"), "tinta": i % 4})
    return casillas


def _dia_de_salida(db: Session, usuario: Usuario, rutas: list) -> date | None:
    """The day the person first set out on any of `rutas` (either version), alone or in a group. By route and not by `Viaje.pais`, which only says where
    the trip is now: a person who came from another zone would get the day of that one, and lose the date when moving on."""
    ids = {x for r in rutas for x in (r, r + datos_viaje.SUFIJO_CAMINATA)}
    return db.scalar(select(func.min(func.coalesce(ViajeTramo.abierto, ViajeTramo.desde))).where(
        ViajeTramo.usuario_id == usuario.id, ViajeTramo.ruta.in_(ids)))


def _album(db: Session, request: Request, usuario: Usuario, pid: str, pais: dict, fechas: dict) -> dict:
    """The sticker album of an ordered trip (the credential idea, generic): one sticker per place of the trip, the start included, in the order of the
    road: {titulo, cuenta, casillas}. The start's date is the day the person began the trip; the others, the day they got there (`pasos_lugar`)."""
    desde = _dia_de_salida(db, usuario, orden.stage_ids(pid))
    sitios = [(pais["inicio"]["nombre"], pais["inicio"]["dibujo"], desde)]
    for r in pais["rutas"]:
        sitios += [(p["nombre"], p["dibujo"], fechas.get(p["id"])) for p in r["paradas"]]
    casillas = _casillas(request, [(n, d) for n, d, _ in sitios], [f for _, _, f in sitios])
    return {"titulo": _t(request, "viaje.album_t"), "cuenta": _t(request, "viaje.pas_cuenta", n=sum(1 for c in casillas if c["fecha"]), m=len(casillas)),
            "casillas": casillas}


def _credencial(db: Session, request: Request, usuario: Usuario, pid: str, pais: dict, fechas: dict) -> tuple[dict, date | None]:
    """La credencial del peregrino (Camino): una casilla por lugar de la ruta más larga, Oviedo incluido: {cuenta, casillas[{nombre, corto, fecha,
    dice, figura, tinta}], desde}. La fecha de Oviedo es el día en que la persona empezó el Camino (su primer tramo, personal o de grupo); la de
    cada pueblo, `pasos_lugar` (sin fecha = sin sello). Sin ids de lugar. Una consulta (el primer tramo); devuelve también ese día."""
    desde = _dia_de_salida(db, usuario, [r["id"] for r in pais["rutas"] + pais["grupo"]])
    larga = max(pais["rutas"], key=lambda r: len(r["paradas"]))
    lugares = [(pais["inicio"]["id"], pais["inicio"]["nombre"], pais["inicio"]["dibujo"], desde)] + [
        (p["id"], p["nombre"], p["dibujo"], fechas.get(p["id"])) for p in larga["paradas"]]
    casillas = _casillas(request, [(n, d) for _, n, d, _ in lugares], [f for *_, f in lugares])
    return {"cuenta": _t(request, "viaje.pas_cuenta", n=sum(1 for c in casillas if c["fecha"]), m=len(casillas)), "casillas": casillas}, desde


def _compostelas(request: Request, usuario: Usuario, pais: dict, fechas: dict, desde: date | None) -> dict:
    """`compostela` (ya pasó por Santiago) y `fisterrana` (ya llegó a Fisterra), solo las que ganó: {nombre, km, desde, hasta, texto}; son de quien
    mira (nombre y apellido de su cuenta). `desde` = cuándo empezó el Camino; `hasta` = cuándo pasó por ese lugar."""
    larga = max(pais["rutas"], key=lambda r: len(r["paradas"]))
    nombre = " ".join(x for x in ((usuario.nombre or "").strip(), (usuario.apellido or "").strip()) if x) or _t(request, "viaje.compo_anonimo")
    salida = {}
    for clave, lid, tx in (("compostela", "santiago", "viaje.compo_texto"), ("fisterrana", "fisterra", "viaje.fister_texto")):
        parada = next((p for p in larga["paradas"] if p["id"] == lid), None)
        f = fechas.get(lid)
        if parada is None or f is None:
            continue
        d, h = (_fecha(request, desde) if desde else ""), _fecha(request, f)
        salida[clave] = {"nombre": nombre, "km": parada["km"], "desde": d, "hasta": h,
                         "texto": _t(request, tx, km=_num(parada["km"]), desde=d or h, hasta=h, lugar=parada["nombre"], inicio=pais["inicio"]["nombre"])}
    return salida


def _sello_oro(request: Request, pais: dict, hecho: bool) -> dict:
    """The gold zone stamp (dances B7): one per zone, gold when the person has the `oro` prize, a pending hole otherwise. Not a route: no scenes."""
    zona = pais["corto"]
    return {"id": f"{pais['pais']}/oro/z", "ruta": "oro", "nombre": _t(request, "viaje.sello_oro_nombre", zona=zona), "estado": "hecho" if hecho else "candado",
            "hecho": hecho, "dorado": True, "zona_oro": True, "numero": None, "cuentas": "", "grupo": False, "grupo_nombre": "", "fecha": "", "dibujo": "",
            "detalle": _t(request, "viaje.sello_oro_hecho" if hecho else "viaje.sello_oro_falta", zona=zona),
            **sello_marca.marca_de(pais, None, oro=True), "reciente": False, "de_paso": False,
            "por_ganar": False, "escenas": {}, "escenas_regreso": {}}


def zonas_del_pasaporte(usuario: Usuario, sellos: list | None = None) -> tuple:
    """The zones with a page in the passport of this person: the zones of `PAISES` and, with the switch on, the ordered trips. With the switch
    off, `sellos` (their rows, already read) adds the ordered trips where they won a stamp WITH A GROUP: the one thing the switch does not hide."""
    from . import viajes_en_orden
    if viajes_en_orden.persona_lo_tiene(usuario):
        return (*datos_viaje.PAISES, *orden.TRIPS)
    con_grupo = {f.pais for f in sellos or () if f.clave != "p" and f.idas >= 1}
    return (*datos_viaje.PAISES, *(z for z in orden.TRIPS if z in con_grupo))


def pasaporte(db: Session, request: Request, usuario: Usuario, *, hoy: date, inscritas: set, de_regreso: set, viste: dict | None = None, completas: set | None = None) -> dict:
    """El pasaporte: una hoja por país con un hueco por ruta personal (sello si hay fila en `sellos`, silueta si no) y, después, los
    sellos de grupo de ese país. Los sellos salen de la tabla, nunca se recalculan."""
    filas = list(db.scalars(select(Sello).where(Sello.usuario_id == usuario.id).order_by(Sello.fecha, Sello.id)))
    fechas = fechas_de_paso(db, usuario)
    if viste is None:
        viste, completas = vestuario.de_zonas_completo(db, usuario.id, zonas_del_pasaporte(usuario))   # lo que lleva en cada zona (una sola consulta)
    completas = completas or set()
    hojas, todos = [], []
    idioma = request.state.idioma
    alcanzados = premios.alcanzados_por_zona(db, usuario.id)
    con_oro = set(db.scalars(select(Premio.zona).where(Premio.usuario_id == usuario.id, Premio.clave == "oro")))   # dances B7
    ocultos = hidden_for(db, usuario.id).people   # blocked or reported people never show their face to this person
    en_grupo = db.execute(select(Grupo.id, Grupo.nombre, Viaje.pais, Viaje.ruta).join(MiembroGrupo, MiembroGrupo.grupo_id == Grupo.id)
                          .join(Viaje, Viaje.grupo_id == Grupo.id)
                          .where(MiembroGrupo.usuario_id == usuario.id, MiembroGrupo.pausado.is_(False), Viaje.ruta.is_not(None))
                          .order_by(Grupo.nombre, Grupo.id)).all()
    nombres_grupo = {f"g{gid}": nombre for gid, nombre in db.execute(select(Grupo.id, Grupo.nombre).where(
        Grupo.id.in_([int(f.clave[1:]) for f in filas if f.clave[1:].isdigit() and f.clave[0] == "g"])))}   # a renamed group shows its new name on old stamps
    # the length of each group trip this person walked ({(«g<id>», route): km}): the stamp says that, not the catalog length of the route
    km_de_grupo = {}
    for gid, ruta_id, km_ruta in db.execute(select(Viaje.grupo_id, ViajeTramo.ruta, ViajeTramo.km_ruta).join(Viaje, Viaje.id == ViajeTramo.viaje_id).where(
            ViajeTramo.usuario_id == usuario.id, Viaje.grupo_id.is_not(None), ViajeTramo.km_ruta.is_not(None)).order_by(ViajeTramo.id)):
        km_de_grupo[(f"g{gid}", ruta_id)] = km_ruta
    visibles = zonas_del_pasaporte(usuario, filas)
    solo_ganados = set(visibles) - set(zonas_del_pasaporte(usuario))   # switch off: of an ordered trip only what they won with a group
    filas = [f for f in filas if f.pais not in solo_ganados or f.clave != "p"]
    for pid in visibles:
        pais = datos_viaje.cargar(pid, idioma)
        propios = {f.ruta: f for f in filas if f.pais == pid and f.clave == "p"}
        slots = [_sello(request, pais, r, r["id"], propios.get(r["id"]), hoy, inscrita=r["id"] in inscritas,
                        con_regreso=r["id"] in de_regreso, viste=viste) for r in pais["rutas"]]
        for f in filas:
            if f.pais == pid and f.clave != "p":
                r = datos_viaje.ruta_de(pid, f.ruta, grupo=True, idioma=idioma) or datos_viaje.ruta_de(pid, f.ruta, idioma=idioma)
                slots.append(_sello(request, pais, r, f.ruta, f, hoy, grupo=True, viste=viste, km_hecho=km_de_grupo.get((f.clave, f.ruta)),
                                    nombre_grupo=nombres_grupo.get(f.clave)))
        # the walking version has its own stamps (earned) and its holes only while the person walks it; never a locked hole
        for r in pais["rutas_caminata"]:
            if r["id"] in propios or r["id"] in inscritas:
                slots.append(_sello(request, pais, r, r["id"], propios.get(r["id"]), hoy, inscrita=r["id"] in inscritas,
                                    con_regreso=r["id"] in de_regreso, viste=viste))
        # un sello personal de una ruta que ya no existe también se conserva
        conocidas = {r["id"] for r in pais["rutas"] + pais["rutas_caminata"]}
        for f in filas:
            if f.pais == pid and f.clave == "p" and f.ruta not in conocidas:
                slots.append(_sello(request, pais, None, f.ruta, f, hoy, viste=viste))
        # la ruta que ya se ganó con un grupo no repite su candado (se veía como «sin ganar» aunque el sello estaba arriba)
        ganadas_grupo = {f.ruta for f in filas if f.pais == pid and f.clave != "p"}
        slots = [x for x in slots if not (x["estado"] == "candado" and not x.get("grupo") and x["ruta"] in ganadas_grupo)]
        # a destination won in one version (running or walking) is not offered as pending in the other
        ganadas_base = {datos_viaje.ruta_base(x["ruta"]) for x in slots if x["hecho"]}
        slots = [x for x in slots if not (x["estado"] == "candado" and not x.get("grupo") and datos_viaje.ruta_base(x["ruta"]) in ganadas_base)]
        # «X de Y destinos» cuenta destinos, la misma cuenta del sello de oro (lugares a los que llegó, con la versión que fuera, en solitario,
        # con grupo o de paso): así el oro y el encabezado nunca se contradicen
        todos_destinos = motor_premios.destinos(pid)
        hechos = len(todos_destinos & alcanzados.get(pid, set()))
        total = len(todos_destinos)
        # las rutas en las que va un grupo suyo: en camino, con el nombre del grupo (y sin repetir el candado de esa ruta)
        camino = []
        for gid, grupo_nombre, de_pais, rid in en_grupo:
            r = (datos_viaje.ruta_de(pid, rid, grupo=True, idioma=idioma) or datos_viaje.ruta_de(pid, rid, idioma=idioma)) if de_pais == pid else None
            if r is not None:
                camino.append({**_sello(request, pais, r, rid, None, hoy, grupo=True, inscrita=True, viste=viste), "id": f"{pid}/{rid}/g{gid}/camino",
                               "grupo": True, "grupo_nombre": grupo_nombre})
        con_grupo = {x["ruta"] for x in camino}
        slots = [x for x in slots if not (x["estado"] == "candado" and x["ruta"] in con_grupo)] + camino
        if pid in solo_ganados:   # nothing pending, no holes
            slots = [x for x in slots if x["hecho"]]
        for x in slots:   # the faces of the people who did a group trip (only for a stamp already earned)
            if x["hecho"] and x.get("grupo") and re.fullmatch(r"[a-z_]+/[a-z_0-9]+/g\d+", x["id"]):
                x.update(sello_marca.caras_de_grupo(db, usuario.id, int(x["id"].rsplit("/g", 1)[1]), ocultos))
        for x in slots:   # V5: los huecos de rutas que van en camino (tuyas inscritas o de un grupo tuyo); el resto, plegado en el sitio
            x["por_ganar"] = x["estado"] == "en_camino" and not x["hecho"]
        extra = {}
        if datos_viaje.con_credencial(pid):   # el Camino: su credencial y, si ya llegó, su Compostela (y su Fisterrana)
            cred, desde = _credencial(db, request, usuario, pid, pais, fechas)
            extra = {"credencial": cred, **_compostelas(request, usuario, pais, fechas, desde)}
        elif pid in orden.TRIPS and pid not in solo_ganados:   # an ordered trip: its sticker album
            extra = {"credencial": _album(db, request, usuario, pid, pais, fechas)}
        hojas.append({"pais": pid, "nombre": pais["nombre"], "variante": pais["variante"], "cuenta": _t(request, "viaje.pas_cuenta_destinos", n=hechos, m=total), "completo": pid in completas, "sellos": slots, "oro": _sello_oro(request, pais, pid in con_oro), **extra})
        todos += [x for x in slots if x["hecho"]]
    en_orden = [f"{f.pais}/{f.ruta}/{f.clave}" for f in filas if f.pais in visibles]
    return {"total": len(todos),
            "texto_total": (_t(request, "viaje.pas_total_grupo", n=len(todos), g=sum(1 for x in todos if x.get("grupo"))) if any(x.get("grupo") for x in todos)
                            else _t(request, "viaje.pas_total_uno" if len(todos) == 1 else "viaje.pas_total", n=len(todos))),
            "hojas": hojas, "orden": en_orden}


def vista_propia(av: dict, textos: dict, estado: str) -> dict:
    """Lo que se pinta bajo el mapa para la ruta en curso o la recién terminada."""
    en = estado == "en_camino"
    return {"km": av["km"], "pct": av["pct"], "resumen": textos["resumen"], "linea": textos["siguiente" if en else "ritmo"],
            "mini": textos["ritmo"] if en else "", "mapa_alt": textos["mapa_alt"]}


def vista_otra(request: Request, pais: dict, ruta: dict, km: float, hecha: bool, detalle: str, estado: str, ritmo: str,
               prefijo: str = "viaje.") -> dict:
    """Lo que se pinta al mirar otra ruta: su avance guardado, cuánto mide y, en camino o sin ruta tras abandonar, desde dónde seguiría si se
    elige (`prefijo` cambia a los textos del grupo). Antes de empezar o tras llegar, debajo va el mismo aviso del viaje (`ritmo`)."""
    av = v.avance(ruta, km)
    mini = ritmo
    if estado in ("en_camino", "sin_ruta"):
        clave = "ruta_guardada" if av["km"] > 0 else "ruta_hecha" if hecha else "ruta_nueva"
        mini = _t(request, prefijo + clave, km=_num(av["km"]))
    cifras = {"km": _num(av["km"]), "total": _num(ruta["km"])}
    return {"km": av["km"], "pct": av["pct"], "resumen": _t(request, "viaje.resumen", **cifras), "linea": detalle, "mini": mini,
            "mapa_alt": _t(request, "viaje.mapa_alt_ruta", pais=pais["nombre"], inicio=pais["inicio"]["nombre"], ruta=ruta["nombre"], **cifras)}


def textos_viaje(request: Request, *, pais: dict, ruta: dict | None, pv: dict, rv: dict | None, av: dict | None, estado: str,
                 sentido: str, ritmo: float, siguiente: dict | None, previa: bool, mirando: bool, g: bool,
                 ritmo_llego: str, ritmo_previa: str, ritmo_empezar: str, cambio: bool = False) -> dict:
    """Los textos de la pantalla de viaje, iguales en el personal y en el de grupo (`g`: claves `viaje.g_*` donde cambian). Lo que difiere
    entra ya armado: `siguiente` ({nombre, faltan} del próximo lugar o None) y el aviso de abajo en «llegó» (`ritmo_llego`), en la salida de
    otro país tras llegar (`ritmo_previa`) y antes de empezar (`ritmo_empezar`)."""
    c = "viaje.g_" if g else "viaje."
    textos = {"resumen": "", "siguiente": "", "ritmo": "", "mapa_alt": "", "llego_t": "", "llego_x": ""}
    if ruta and av:
        textos["resumen"] = _t(request, "viaje.resumen", km=_num(av["km"]), total=_num(rv["km"]))
        if estado == "en_camino":
            if siguiente:
                textos["siguiente"] = _t(request, c + "faltan_para", km=_num(max(0.1, round(siguiente["faltan"], 1))), lugar=siguiente["nombre"])
            dur = _duracion(request, av["faltan"], ritmo)
            textos["ritmo"] = _t(request, c + "ritmo", dur=dur) if dur else ""
            textos["mapa_alt"] = _t(request, c + "mapa_alt_camino", pais=pais["nombre"], inicio=pv["inicio"]["nombre"], ruta=rv["nombre"],
                                    km=_num(av["km"]), total=_num(rv["km"]))
        else:
            textos["llego_t"] = _t(request, "viaje.g_llegaron" if g else "viaje.llegaste", ruta=rv["nombre"])
            textos["llego_x"] = _t(request, c + "regreso_llego_x", lugar=pv["inicio"]["nombre"]) if sentido == "regreso" else ruta["dato"]
            textos["mapa_alt"] = _t(request, c + "mapa_alt_llego", pais=pais["nombre"], ruta=rv["nombre"])
    else:
        textos["mapa_alt"] = _t(request, "viaje.mapa_alt_vacio", pais=pais["nombre"])
    if estado == "llego":
        textos["ritmo"] = ritmo_llego
    if estado == "sin_empezar":
        textos["ritmo"] = "" if mirando else ritmo_previa if previa else ritmo_empezar
    if mirando:
        textos["mirando"] = _t(request, c + ("mirando_cambio" if cambio else "mirando"))   # auto-started route: looking is a real change
    return textos


def filas_viaje(request: Request, *, pais: dict, rutas: list, ruta: dict | None, av: dict | None, sentido: str, textos: dict, estado: str,
                ritmo: float, guardado: dict, guardado_r: dict, guardado_otra: dict | None = None, previa_cambio: dict | None = None, hechas: set, regresadas: set, recomendada: str | None, en_curso: str | None,
                abre_de, escenas_en: set, de_regreso: set, g: bool, extra=None, cerradas: dict | None = None, otras: dict | None = None,
                cerradas_cortas: dict | None = None) -> list[dict]:
    """Una fila por ruta del país, igual en el personal y en el de grupo (`g`: textos `viaje.g_*`). `abre_de(r)` dice si ya se puede
    el regreso; `escenas_en` son las rutas con salida a la vista (inscritas o empezadas) y `de_regreso` las del regreso. `extra(r, s, base,
    propia)` (solo el grupo) devuelve lo que se agrega a cada vista: las personas de esa ruta y sentido. `cerradas` = {id de ruta: el texto de por
    qué sigue cerrada} (los niveles aún sin abrir): esa fila sale con `locked` y su texto en lugar del renglón de abajo; nunca cambia de alto.
    `otras` = {id: ruta} de la otra versión ya medida como la mide este viaje (en grupo, por las personas); sin ella, las del catálogo."""
    c = "viaje.g_" if g else "viaje."
    filas = []
    todas = gemelas(pais) | (otras or {})

    def linea_de(x: dict) -> str:   # «320 km · unas 6 semanas»; a group trip first says the count: «320 km: 80 km por cada una de las 4 personas»
        km, dur = x["km"], _duracion(request, x["km"], ritmo)
        personas = round(km / x["km_pp"]) if g and x.get("km_pp") else 1
        if personas > 1:
            cuenta = {"km": _num(km), "pp": _num(x["km_pp"]), "n": personas}
            return _t(request, c + "fila_personas", dur=dur, **cuenta) if dur else _t(request, c + "fila_personas_sin_ritmo", **cuenta)
        return _t(request, c + "fila", km=_num(km), dur=dur) if dur else _t(request, "viaje.fila_sin_ritmo", km=_num(km))

    for r in rutas:
        gk, gr = guardado.get(r["id"], 0.0), guardado_r.get(r["id"], 0.0)
        motivo = (cerradas or {}).get(r["id"])
        # change mode: what choosing this route would start with (one function: the choice itself). Never promised for a closed route (it shows the
        # lock and why) nor for one already finished (it says so)
        llevaria = None if motivo or r["id"] in hechas else (previa_cambio or {}).get(r["id"])
        if llevaria is not None:
            gk = llevaria["km"]
            casi = llevaria["km"] >= CASI_TERMINADA * r["km"]   # it would start almost at the finish line: say so (never blocked)
            cifras = {"km": _num(llevaria["km"]), "total": _num(r["km"]), "guardados": _num(llevaria["guardados"])}
            base_txt = _t(request, c + "empezaria", **cifras)
            frase = f"{base_txt} {_t(request, c + 'empezaria_guardados', **cifras)}" if llevaria["guardados"] >= 0.1 else base_txt
            corto = _t(request, c + "casi_corto") if casi else _t(request, c + "llevaria_corto", km=_num(llevaria["km"]))   # short: fits the card
            llevaria = {**llevaria, "total": r["km"], "casi": casi, "texto": corto,
                        "detalle": f"{frase}. {_t(request, c + 'casi')}" if casi else f"{frase}."}
        detalle = linea_de(r)
        otra = todas.get(id_de_version(r["id"], "correr" if r.get("caminata") else "caminar"))
        abre = abre_de(r)
        es_la_ruta = ruta is not None and r["id"] == ruta["id"]
        regresado = r["id"] in regresadas

        def vista_en(s: str, rr: dict = r) -> dict:
            """The view of route `rr` (this one or its twin version) looking in direction `s`."""
            mia = rr is r
            propia = mia and es_la_ruta and s == sentido
            if propia:
                base = vista_propia(av, textos, estado)
            else:
                pl, rl = _lado(pais, rr, s)
                if mia:
                    lleva, hecha = (gr, regresado) if s == "regreso" else (gk, r["id"] in hechas)
                else:   # the twin keeps its own saved km; it has no saved way back here
                    lleva, hecha = ((guardado_otra or {}).get(rr["id"], 0.0) if s == "ida" else 0.0), rr["id"] in hechas
                base = vista_otra(request, pl, rl, lleva, hecha, linea_de(rr), estado, textos["ritmo"], c)
                if mia and llevaria is not None and s == "ida":
                    base["mini"] = llevaria["detalle"]
            if rr.get("caminata"):   # only the walking version has its line (the screen tolerates its absence)
                base["version"] = etiqueta_version(request, rr)
            if extra is not None:
                base |= extra(rr, s, base, propia)
            return _en_mapa(request, pais, rr, base, s)

        suyo = sentido if es_la_ruta else "ida"
        vista = vista_en(suyo)
        # both versions of the route, so the screen shows the right km and line when the person picks one: each version keeps its own saved km
        # (`guardado` for this one, `guardado_otra` for its twin), and `mini` never promises km that the picked version will not carry
        versiones = {}
        for x in (r, otra):
            if x is None:
                continue
            propia_v = x is r
            km_x = gk if propia_v else (guardado_otra or {}).get(x["id"], 0.0)
            if propia_v:
                mini = vista["mini"]
            elif estado in ("en_camino", "sin_ruta"):
                mini = _t(request, c + ("ruta_guardada" if km_x > 0 else "ruta_hecha" if x["id"] in hechas else "ruta_nueva"), km=_num(round(km_x, 1)))
            else:
                mini = textos["ritmo"]
            versiones[version_de(x["id"])] = {"km": x["km"], "linea": linea_de(x), "etiqueta": etiqueta_version(request, x), "mini": mini,
                                              "resumen": _t(request, "viaje.resumen", km=_num(min(km_x, x["km"])), total=_num(x["km"])),
                                              "pct": round(min(100.0, km_x / x["km"] * 100), 1)}
            if not propia_v:   # a whole row of the twin (its stops, km and view) so the map draws the version picked, not only the list
                versiones[version_de(x["id"])]["fila"] = {**_ruta(x), "vista": vista_en(suyo, x)}
        sentidos = {s: vista_en(s) for s in v.SENTIDOS} if abre else None
        for lo_que_se_ve in (vista, *(sentidos or {}).values(), *versiones.values()) if motivo else ():
            lo_que_se_ve["mini"] = motivo   # the same line, the same height: the reason replaces what it would say
        filas.append({**_ruta(r), "version": version_de(r["id"]), "versiones": versiones, "locked": bool(motivo), **({"motivo": (cerradas_cortas or {}).get(r["id"]) or motivo} if motivo else {}), "avance_km": round(min(gk, r["km"]), 1), "pct": round(min(100.0, gk / r["km"] * 100), 1),
                      "regreso_km": round(min(gr, r["km"]), 1), "regreso_pct": round(min(100.0, gr / r["km"] * 100), 1),
                      **({"llevaria": llevaria} if llevaria is not None else {}),
                      "hecha": r["id"] in hechas, "recomendada": r["id"] == recomendada and r["id"] not in hechas,
                      "en_curso": r["id"] == en_curso, "detalle": detalle, "sentido": suyo, "puede_regreso": abre,
                      "vista": vista, "sentidos": sentidos,
                      "escenas": _escenas(pais, r, r["id"] in escenas_en, r["id"] in hechas),
                      "escenas_regreso": _escenas(pais, r, r["id"] in de_regreso, regresado, "regreso")})
    return filas


def respuesta_viaje(*, pais_id: str, pais: dict, idioma: str, estado: str, previa: bool, ruta: dict | None, rv: dict | None, av: dict | None,
                    sentido: str, textos: dict, filas: list[dict], hoy: date, version: str = "correr",
                    ya_llego: bool = True) -> dict:
    """Lo que comparten `/api/viaje` y `/api/grupos/{gid}/viaje`; cada `armar` le agrega lo suyo. `version` (`correr` | `caminar`): la de la ruta
    en curso o la última (la que traen las filas) y con qué se abre el selector; `ya_llego`: sin una primera llegada solo se ofrece el país actual (Holanda y el Camino esperan a la primera llegada); `puede_version`: se puede elegir al empezar (nunca en camino ni al mirar)."""
    fila = next((x for x in filas if ruta and x["id"] == ruta["id"]), None)
    en_ruta = {**_ruta(ruta), **{k: fila[k] for k in ("sentido", "puede_regreso", "escenas", "escenas_regreso")}} if fila else None
    paso = vestuario_motor.paso(pais_id, rv, av["km"], idioma, sentido) if estado == "en_camino" and av else None   # el globito de «cosa nueva»
    mapa = _mapa(pais) | _life(pais, hoy)
    if "vida" in mapa:
        _add_life(pais, filas, mapa["vida"])
    return {**({"paso": paso} if paso else {}), "estado": estado,
            "pais": {"id": pais_id, "nombre": pais["nombre"], "corto": pais["corto"], "variante": datos_viaje.variante_de(pais, idioma)},
            "paises": [{"id": p, "corto": datos_viaje.cargar(p, idioma)["corto"]} for p in datos_viaje.PAISES if ya_llego or p == pais_id],
            "previa": previa,
            "version": version, "puede_version": estado != "en_camino" and not textos.get("mirando"),
            "mapa": mapa, "ruta": en_ruta, "km": av["km"] if av else 0.0, "pct": av["pct"] if av else 0.0,
            "faltan": av["faltan"] if av else 0.0, "textos": textos, "rutas": filas}


def texto_zona_terminada(request: Request, pais_id: str, pais: dict, rutas_en, hechas: set, g: bool) -> str | None:
    """«Terminaron {zona}. Siguiente zona: {zona2} · {ruta}» once every route the group (or person) can start in the zone is done and another
    zone has something pending; None otherwise. `rutas_en(pais_id)` = the routes that can be started there."""
    propias = rutas_en(pais_id)
    if not propias or any(r["id"] not in hechas for r in propias):
        return None
    otra = viaje_estado.siguiente_zona(pais_id, rutas_en, hechas)
    if otra is None:
        return None
    destino = datos_viaje.cargar(otra[0], request.state.idioma)
    return _t(request, "viaje.g_zona_terminada" if g else "viaje.zona_terminada", zona=pais["corto"], zona2=destino["corto"],
              ruta=viaje_estado.primera_pendiente(otra[1])["nombre"])


def texto_algo_mas_largo(request: Request, pais_id: str, rutas_en, hechas: set, pendientes: list, recomendada: str, terminada: dict | None,
                         ritmo_real: float, g: bool) -> str | None:
    """After an arrival: when the recommendation of this zone is much shorter (less than half) than the route just finished and ANOTHER zone has a
    startable pending route at least half that long that the real pace (`ritmo_real`, km a week; 0 = no data: nothing) finishes in
    `SEMANAS_META` weeks, one short line pointing to the longest of those. None otherwise. `rutas_en(pais_id)` = the routes that can be started."""
    elegida = next((r for r in pendientes if r["id"] == recomendada), None)
    if terminada is None or elegida is None or ritmo_real <= 0 or elegida["km"] * 2 >= terminada["km"]:
        return None
    mejor = None
    for otro in datos_viaje.PAISES:
        for r in rutas_en(otro) if otro != pais_id else []:
            cabe = r["id"] not in hechas and r["km"] * 2 >= terminada["km"] and r["km"] / ritmo_real <= SEMANAS_META + 1e-9
            if cabe and (mejor is None or r["km"] > mejor[1]["km"]):
                mejor = (otro, r)
    if mejor is None:
        return None
    zona = datos_viaje.cargar(mejor[0], request.state.idioma)["corto"]
    return _t(request, "viaje.g_algo_largo" if g else "viaje.algo_largo", ruta=mejor[1]["nombre"], km=_num(mejor[1]["km"]), zona=zona)


def armar(db: Session, request: Request, usuario: Usuario, pais_id: str | None = None) -> dict:
    """El estado de «Tu viaje» de esta persona (revisa la llegada primero). Es lo único que sale por la API. `pais_id` (de `?pais=`, lista
    blanca; uno raro se ignora) solo se mira para ver las rutas de un país antes de empezar, sin ruta tras abandonar (`sin_ruta`) o, tras
    llegar, antes de elegir la siguiente (`previa`: se ve como «sin empezar» de ese país, con lo que sobró). Con el viaje en camino, `?pais=`
    solo deja mirar (`previa` y `textos.mirando` = por qué no se elige; nada se guarda ni se cambia); sin él manda el viaje."""
    hoy = hora.hoy_de(request.app.state.reloj, crudo_de(db, usuario))
    idioma = request.state.idioma
    viaje_estado.revisar(db, usuario, hoy)
    viaje_estado.auto_iniciar(db, usuario, hoy)
    viaje_real = viaje_estado.viaje_de(db, usuario)
    viaje_completo = viaje_real   # an ordered trip (switch on) is told apart in `orden`; the rest of the answer is the one of a person with no trip
    if viaje_etapas.es_orden(viaje_real):
        viaje_real = None
    pedido = pais_id if pais_id in datos_viaje.PAISES else None
    suelto = viaje_real is not None and viaje_real.ruta is None and bool(viaje_real.abandonado)   # abandonó: se mira como sin ruta
    mirando = viaje_real is not None and viaje_real.ruta is not None and pedido is not None   # en camino: solo mirar (cualquier país, también el propio)
    previa = mirando or (viaje_real is not None and viaje_real.ruta is None and not suelto and pedido is not None and pedido != viaje_real.pais)
    viaje = None if previa or suelto else viaje_real
    pais_id = pedido if pedido and viaje is None else viaje_real.pais if viaje_real is not None else datos_viaje.PAISES[0]
    pais = datos_viaje.cargar(pais_id, idioma)
    ultima, sentido = viaje_estado.ultima_ruta(db, viaje) if viaje is not None else (None, "ida")
    # the rows are the trip's version; after abandoning, the version of the route that was left (its saved km live there); with no trip
    # (new, or looking at another country) the one the person's history suggests
    recuerdo = viaje_estado.ultima_ruta(db, viaje_real)[0] if suelto else None
    if mirando or viaje is not None:
        version = version_de(viaje_real.ruta if mirando else (viaje.ruta or ultima))
    else:
        version = version_de(recuerdo) if recuerdo else viaje_km.version_sugerida(db, usuario.id, hoy)
    rutas = pais["rutas_caminata" if version == "caminar" else "rutas"]
    actividades = viaje_km.de_persona(db, usuario.id, hoy - timedelta(days=27))
    ritmo, ritmo_texto = v.ritmo_semanal(actividades, hoy), v.ritmo_para_texto([actividades], hoy)
    sellos = {f.ruta: f for f in db.scalars(select(Sello).where(Sello.usuario_id == usuario.id, Sello.pais == pais_id, Sello.clave == "p"))}
    hechas = set(sellos)
    # saved km of both versions of every route (the picker shows the other version's own progress too), also when looking at another country
    guardado = viaje_estado.km_por_ruta(db, usuario, viaje_real, pais["rutas"] + pais["rutas_caminata"]) if viaje_real is not None else {}
    inscritas = viaje_estado.rutas_inscritas(db, viaje_real)
    de_regreso = viaje_estado.rutas_inscritas(db, viaje_real, "regreso")
    empezadas = [r for r in rutas if r["id"] in de_regreso]
    guardado_r = viaje_estado.km_por_ruta(db, usuario, viaje_real, empezadas, "regreso") if empezadas else {}
    gemelas_ = pais["rutas"] if version == "caminar" else pais["rutas_caminata"]   # the other version of each route keeps its own saved km
    guardado_otra = viaje_estado.km_por_ruta(db, usuario, viaje_real, gemelas_) if viaje_real is not None else {}
    abiertos = viaje_niveles.abiertos(db, uid=usuario.id)
    cerradas = viaje_niveles.motivos(lambda clave, **vars: _t(request, clave, **vars), rutas, abiertos, False)
    cortas = viaje_niveles.motivos(lambda clave, **vars: _t(request, clave, **vars), rutas, abiertos, False, corto=True)
    para_empezar = viaje_niveles.solo_abiertas(rutas, abiertos)   # the recommendation is always a route that can be started
    pendientes = [r for r in para_empezar if r["id"] not in hechas] or para_empezar

    en_curso = viaje.ruta if viaje is not None else None
    abierto = viaje_estado.tramo_abierto(db, viaje_real) if viaje_real is not None and viaje_real.ruta is not None else None
    cambio = viaje_estado.auto_cambiable(abierto, hoy)   # the route was started by the system and may still be swapped without losing km
    estado = "sin_ruta" if suelto else "sin_empezar" if viaje is None else "en_camino" if en_curso else "llego"
    # after an arrival with real pace data: the longest pending route that pace finishes in SEMANAS_META weeks (the same one the auto start takes)
    recomendada = (v.mas_larga_que_cabe(pendientes, ritmo, SEMANAS_META) if estado == "llego" else None) or v.recomendada(pendientes, ritmo, SEMANAS_META)
    ult = viaje_estado._ultimo(db, viaje) if viaje is not None else None
    ruta = viaje_largo.de_tramo(pais_id, ult, False, idioma) if ult is not None else None
    rutas = viaje_estado.rutas_vigentes(db, viaje_real, pais_id, rutas, idioma)   # a route with a lap in progress keeps the length it started with
    km = ((guardado_r if sentido == "regreso" else guardado).get(en_curso, 0.0) if en_curso else ruta["km"] if ruta else 0.0)
    sobrante = viaje_estado.sobrante(db, usuario) if estado == "llego" or (previa and not mirando) else 0.0
    pv, rv = _lado(pais, ruta, sentido) if ruta else (pais, None)   # como se lee en el sentido en que va
    av = v.avance(rv, km) if ruta else None

    siguiente = parada = None
    if ruta and av:
        parada = av["actual"]["nombre"] if av["actual"] else None
        if av["siguiente"]:
            siguiente = {"nombre": av["siguiente"]["nombre"], "km": av["siguiente"]["km"], "faltan": round(av["siguiente"]["km"] - km, 1)}
    con_sobrante = _t(request, "viaje.sobrante", km=_num(sobrante)) if sobrante >= 0.1 else _t(request, "viaje.sin_sobrante")
    if estado == "llego":   # every route of the zone done: say where to go next instead of leaving the picker without a recommendation
        zona = texto_zona_terminada(
            request, pais_id, pais, lambda p: viaje_niveles.solo_abiertas(datos_viaje.cargar(p, idioma)["rutas_caminata" if version == "caminar" else "rutas"], abiertos),
            {s for (s,) in db.execute(select(Sello.ruta).where(Sello.usuario_id == usuario.id, Sello.clave == "p"))}, False)
        con_sobrante = f"{con_sobrante} {zona}" if zona else con_sobrante
        largo = texto_algo_mas_largo(
            request, pais_id, lambda p: viaje_niveles.solo_abiertas(datos_viaje.cargar(p, idioma)["rutas_caminata" if version == "caminar" else "rutas"], abiertos),
            hechas, pendientes, recomendada, ruta, ritmo, False)
        con_sobrante = f"{con_sobrante} {largo}" if largo else con_sobrante
    textos = textos_viaje(request, pais=pais, ruta=ruta, pv=pv, rv=rv, av=av, estado=estado, sentido=sentido, ritmo=ritmo_texto, siguiente=siguiente,
                          previa=previa, mirando=mirando, g=False, ritmo_llego=con_sobrante, ritmo_previa=con_sobrante,
                          ritmo_empezar=_t(request, "viaje.empezar_x"), cambio=cambio)
    regresadas = {r for r, f in sellos.items() if f.regresos >= 1}
    previa_rutas = {r["id"]: p for r in rutas if r["id"] != viaje_real.ruta and (p := viaje_estado.previa_cambio(db, usuario, r["id"], hoy)) is not None} \
        if (cambio or estado == "llego") and viaje_real is not None and pais_id == viaje_real.pais else {}
    filas = filas_viaje(request, pais=pais, rutas=rutas, ruta=ruta, av=av, sentido=sentido, textos=textos, estado=estado, ritmo=ritmo_texto,
                        guardado=guardado, guardado_r=guardado_r, guardado_otra=guardado_otra, previa_cambio=previa_rutas, hechas=hechas, regresadas=regresadas,
                        recomendada=recomendada, en_curso=en_curso,
                        abre_de=lambda r: r["id"] in sellos and sellos[r["id"]].idas >= 1 and v.tiene_regreso(pais["inicio"]["id"], r),
                        escenas_en=inscritas, de_regreso=de_regreso, g=False, cerradas=cerradas, cerradas_cortas=cortas)
    viste, completas = vestuario.de_zonas_completo(db, usuario.id, zonas_del_pasaporte(usuario))   # lo que lleva en cada zona: una sola consulta, también para el pasaporte
    respuesta = {**respuesta_viaje(pais_id=pais_id, pais=pais, idioma=idioma, estado=estado, previa=previa, ruta=ruta, rv=rv, av=av, sentido=sentido,
                                   textos=textos, filas=filas, hoy=hoy, version=version,
                                   ya_llego=viaje_etapas.tiene(usuario)   # with the switch on every trip is offered, the same list on every screen
                                   or db.scalar(select(Sello.id).where(Sello.usuario_id == usuario.id, Sello.pais.in_(datos_viaje.PAISES)).limit(1)) is not None),
                 "sobrante": sobrante, "parada": parada, "siguiente": siguiente, "recomendada": recomendada,
                 "pasaporte": pasaporte(db, request, usuario, hoy=hoy, inscritas=inscritas, de_regreso=de_regreso, viste=viste, completas=completas), "foto": perfil.urls_foto(db, [usuario.id]).get(usuario.id),
                 "reloj": usuario.id in tubo.con_reloj(db, [usuario.id])}
    puesto = viste.get(pais_id, []) if estado in ("en_camino", "llego") else []   # la zona del viaje (sin viaje, sin nada)
    pet = premios.mascotas_de(db, [usuario.id], pais_id).get(usuario.id) if estado in ("en_camino", "llego") else None
    en_orden = {"orden": viaje_etapas.estado(db, usuario, viaje_completo, hoy, idioma)} if viaje_etapas.tiene(usuario) else {}   # only with the switch on
    return {**respuesta, **({"cambio": True} if cambio else {}), **({"viste": puesto} if puesto else {}), **({"mascota": pet} if pet else {}), **en_orden}   # sin nada, las claves no salen


@router.get("/api/viaje")
def ver(request: Request, pais: str | None = None, usuario=Depends(actual), db=Depends(get_db)):
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401, headers=_SIN_CACHE)
    return JSONResponse(armar(db, request, usuario, pais), headers=_SIN_CACHE)


@router.post("/api/viaje/elegir")
def elegir(request: Request, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    """Empieza el viaje o cambia (o elige la siguiente) ruta, en `sentido` «ida» (si no viene) o «regreso» y en `version` «correr» (si no
    viene) o «caminar» (la ruta `<id>__caminata`). Lo hecho en la ruta anterior se guarda. 400 si el país, la ruta, la versión o el sentido no
    existen, si el regreso aún no está abierto o si se pide la otra versión con un viaje en camino (para cambiarla se abandona y se empieza)."""
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401, headers=_SIN_CACHE)
    pais, ruta = str(form.get("pais") or ""), str(form.get("ruta") or "")
    version = version_pedida(form, ruta)
    if version is None:
        return JSONResponse({"error": "version"}, status_code=400, headers=_SIN_CACHE)
    if pais in orden.TRIPS:   # an ordered trip: only for who has the switch on; for anybody else it does not exist
        return _elegir_orden(request, db, usuario, pais, ruta, version)
    ruta = id_de_version(ruta, version)
    viaje = viaje_estado.viaje_de(db, usuario)
    if pais not in datos_viaje.PAISES or datos_viaje.ruta_de(pais, ruta) is None:
        return JSONResponse({"error": "ruta"}, status_code=400, headers=_SIN_CACHE)
    if viaje is not None and viaje.ruta is not None and version_de(viaje.ruta) != version and not viaje_etapas.es_orden(viaje):   # the version is chosen at the start
        return JSONResponse({"error": "version"}, status_code=400, headers=_SIN_CACHE)
    sentido = str(form.get("sentido") or "ida")
    tramos = viaje_estado._tramos(db, viaje) if viaje is not None else []
    if sentido != "regreso" and not viaje_niveles.puede_elegir(db, pais, ruta, tramos, uid=usuario.id):   # a return is the second half of a route already earned
        return JSONResponse({"error": "nivel"}, status_code=400, headers=_SIN_CACHE)
    # antes de empezar o de cambiar de país, un regreso solo pasa si ya está abierto (así un pedido rechazado no mueve nada)
    if sentido not in v.SENTIDOS or (sentido == "regreso" and (viaje is None or (
            viaje.pais != pais and not viaje_estado.puede_regreso(db, usuario.id, pais, datos_viaje.ruta_de(pais, ruta))))):
        return JSONResponse({"error": "sentido"}, status_code=400, headers=_SIN_CACHE)
    hoy: date = hora.hoy_de(request.app.state.reloj, crudo_de(db, usuario))
    llegada = None
    try:
        if viaje_etapas.es_orden(viaje) and viaje.pais != pais:
            viaje_etapas.dejar(db, usuario, pais, hoy)   # leaving an ordered trip: its stage under way stays saved
            viaje = viaje_estado.viaje_de(db, usuario)
        if viaje is not None and viaje.pais != pais:
            viaje_estado.cambiar_pais(db, usuario, pais, hoy)   # solo si ya llegó (sin ruta en curso); si no, ValueError -> 400
            viaje = viaje_estado.viaje_de(db, usuario)
        if viaje is None:
            try:
                viaje_estado.empezar(db, usuario, pais, ruta, hoy)
            except IntegrityError:   # otra pestaña lo empezó al mismo tiempo: se trata como un cambio de ruta
                db.rollback()
                viaje_estado.elegir(db, usuario, ruta, hoy)
        else:
            llegada = viaje_estado.elegir(db, usuario, ruta, hoy, sentido)
    except ValueError:
        return JSONResponse({"error": "ruta"}, status_code=400, headers=_SIN_CACHE)
    # `llegada_ahora`: the route was completed by the km that were left over, at the moment of choosing it (so the screen can celebrate it)
    return JSONResponse({**armar(db, request, usuario), **({"llegada_ahora": True} if llegada else {})}, headers=_SIN_CACHE)


def _elegir_orden(request: Request, db: Session, usuario, pais: str, ruta: str, version: str) -> JSONResponse:
    """`/api/viaje/elegir` on an ordered trip: starts it (no `ruta`: the stage the order rule gives) or changes stage by hand. 400 `ruta` when the
    person has not the switch or the stage does not exist; 400 `etapa_cerrada` (with `terminar` and a `mensaje` naming the stage to finish first)
    when the stage is closed."""
    if not viaje_etapas.tiene(usuario):
        return JSONResponse({"error": "ruta"}, status_code=400, headers=_SIN_CACHE)
    hoy: date = hora.hoy_de(request.app.state.reloj, crudo_de(db, usuario))
    idioma = request.state.idioma
    llegada = None
    try:
        for intento in range(2):
            try:
                llegada = viaje_etapas.elegir(db, usuario, pais, ruta or None, hoy, version)
                break
            except IntegrityError:   # another tab started the trip at the same time: the second try is a change of stage
                db.rollback()
                if intento:
                    raise
    except viaje_etapas.EtapaCerrada as cerrada:
        nombre = orden.route(pais, cerrada.terminar, None, idioma)["nombre"]
        return JSONResponse({"error": "etapa_cerrada", "terminar": {"id": cerrada.terminar, "nombre": nombre},
                             "mensaje": _t(request, "viaje.etapa_cerrada", etapa=nombre)}, status_code=400, headers=_SIN_CACHE)
    except ValueError:
        return JSONResponse({"error": "ruta"}, status_code=400, headers=_SIN_CACHE)
    return JSONResponse({**armar(db, request, usuario), **({"llegada_ahora": True} if llegada else {})}, headers=_SIN_CACHE)


@router.post("/api/viaje/abandonar")
def abandonar(request: Request, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    """Deja la ruta en curso (`ruta`, la que se está viendo): el viaje queda sin ruta. Repetirlo, o mandar una que ya no es la actual, no
    cambia nada. 400 sin `ruta`."""
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401, headers=_SIN_CACHE)
    ruta = str(form.get("ruta") or "")
    if not ruta:
        return JSONResponse({"error": "ruta"}, status_code=400, headers=_SIN_CACHE)
    viaje_estado.abandonar(db, usuario, ruta, hora.hoy_de(request.app.state.reloj, crudo_de(db, usuario)))
    return JSONResponse(armar(db, request, usuario), headers=_SIN_CACHE)


@router.post("/api/viaje/ocultar")
def ocultar(form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    """«Ahora no» a la invitación de Hoy: ya no vuelve (el segmento Tu viaje sigue). Idempotente; solo en la cuenta propia."""
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401, headers=_SIN_CACHE)
    if db.get(AvisoOculto, (usuario.id, viaje_estado.AVISO_HOY)) is None:
        db.add(AvisoOculto(usuario_id=usuario.id, aviso_id=viaje_estado.AVISO_HOY, huella="0"))
        try:
            db.commit()
        except IntegrityError:   # otra pestaña lo guardó al mismo tiempo: ya está
            db.rollback()
    return JSONResponse({"ok": True}, headers=_SIN_CACHE)
