"""Rutas de «Tu viaje» como datos: `viaje/<pais>.yaml`. Agregar una ruta = editar ese archivo (y su prueba de distancias).
Cada lugar (paradas y ciudad de salida) lleva un `id` fijo: el mismo en todas las rutas; nunca se cambia (está en la base)."""
import math
import re
from datetime import date
from pathlib import Path

import yaml

CARPETA = Path(__file__).parent
TIPOS = ("camino", "secciones", "region")   # zone kinds (docs/PLAN_RUTAS_CAMINATA.md); `region` when the yaml says nothing
PAISES = ("yucatan", "holanda", "camino_primitivo")   # el primero es el que se ve si nadie ha elegido
IDIOMA_BASE = "es"   # los textos del yaml están en español; `nombre_en` y `dato_en` son opcionales (sin ellos, sale el español)


SUFIJO_CAMINATA = "__caminata"   # walking version of a route: id `<id>__caminata`, derived by the loader (docs/PLAN_RUTAS_CAMINATA.md)
ESCALA_CAMINATA = 4              # walking routes are 1/4 of the length


ID_LUGAR = re.compile(r"[a-z][a-z0-9_]{0,29}")


class ViajeError(ValueError):
    """El archivo de un país está mal armado (mensaje en español)."""


def _id_lugar(x, donde: str) -> str:
    if not isinstance(x, str) or not ID_LUGAR.fullmatch(x):
        raise ViajeError(f"{donde}: «{x}» no es un id de lugar (minúsculas, números y guion bajo)")
    return x


def _parada(p, donde: str) -> dict:
    if not isinstance(p, (list, tuple)) or len(p) not in (6, 7):
        raise ViajeError(f"{donde}: cada parada es [id, nombre, longitud, latitud, km, dibujo] (y, si quieres, su nombre en inglés)")
    lid, nombre, lon, lat, km, dibujo = p[:6]
    lid = _id_lugar(lid, donde)
    if not all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (lon, lat, km)):
        raise ViajeError(f"{donde}: longitud, latitud y km de «{nombre}» deben ser números")
    if km <= 0:
        raise ViajeError(f"{donde}: el km de «{nombre}» debe ser mayor que 0")
    return {"id": lid, "nombre": str(nombre), "nombre_en": str(p[6]) if len(p) == 7 and p[6] else "", "lon": float(lon), "lat": float(lat),
            "km": float(km), "dibujo": str(dibujo)}


def _ruta(r: dict, ids: set, donde: str) -> dict:
    rid = str(r.get("id") or "")
    if not rid:
        raise ViajeError(f"{donde}: una ruta no tiene id")
    if rid in ids:
        raise ViajeError(f"{donde}: id repetido «{rid}»")
    ids.add(rid)
    paradas = [_parada(p, f"{donde}/{rid}") for p in r.get("paradas") or []]
    if not paradas:
        raise ViajeError(f"{donde}/{rid}: sin paradas")
    kms = [p["km"] for p in paradas]
    if any(b <= a for a, b in zip(kms, kms[1:])):
        raise ViajeError(f"{donde}/{rid}: los km de las paradas deben ir creciendo")
    km = r.get("km")
    if not isinstance(km, (int, float)) or isinstance(km, bool) or float(km) != kms[-1]:
        raise ViajeError(f"{donde}/{rid}: la última parada debe estar en el km de la ruta ({km})")
    return {"id": rid, "nombre": str(r.get("nombre") or rid), "nombre_en": str(r.get("nombre_en") or ""), "km": float(km), "paradas": paradas,
            "dato": str(r.get("dato") or ""), "dato_en": str(r.get("dato_en") or "")}


def es_caminata(ruta_id: str | None) -> bool:
    """¿Es el id de la versión caminata de una ruta?"""
    return bool(ruta_id) and ruta_id.endswith(SUFIJO_CAMINATA)


def ruta_base(ruta_id: str) -> str:
    """El id de la ruta sin el sufijo de caminata (el mismo id si ya es la versión corriendo)."""
    return ruta_id[:-len(SUFIJO_CAMINATA)] if es_caminata(ruta_id) else ruta_id


def km_caminata(km: float) -> int:
    """Largo de la versión caminata: ¼, a 5 km si queda menos de 100 y a 10 km si no (mínimo 5)."""
    cuarto = km / ESCALA_CAMINATA
    paso = 5 if cuarto < 100 else 10
    return max(paso, int(cuarto / paso + 0.5) * paso)


def derivar_caminata(ruta: dict) -> dict:
    """La versión caminata de una ruta: mismos lugares, km enteros en proporción al total redondeado, estrictamente crecientes y la
    última parada en el total. Con más paradas que km, las paradas ganan (el total sube lo justo)."""
    total = max(km_caminata(ruta["km"]), len(ruta["paradas"]))
    n = len(ruta["paradas"])
    kms = [max(1, int(p["km"] / ruta["km"] * total + 0.5)) for p in ruta["paradas"]]
    kms[-1] = total
    for i in range(1, n):   # forward: strictly increasing
        kms[i] = max(kms[i], kms[i - 1] + 1)
    for i in range(n - 2, -1, -1):   # backward: leave room for the last stop (= total)
        kms[i] = min(kms[i], kms[i + 1] - 1)
    return {**ruta, "id": ruta["id"] + SUFIJO_CAMINATA, "km": float(total), "caminata": True, "km_base": ruta["km"],   # km_base: the running km, to compare «de paso» arrivals exactly
            "paradas": [{**p, "km": float(k), "km_base": p["km"]} for p, k in zip(ruta["paradas"], kms)]}


# ---- Map life (docs/PLAN_MAPA.md): `vida` in the country's yaml, hand-placed things with a curious fact ----
LIFE_MIN_KM = {1: 40.0, 2: 25.0, 3: 12.0}   # by level: nothing else (another thing or a route place) may be closer than this
LIFE_REACTIONS = ("jump", "wiggle", "fly", "glow")
LIFE_SURPRISES = ("alux", "asteroide")
LIFE_HIDEOUTS = 3   # the alux moves between these, one per day
KM_PER_DEGREE = 111.32


def km_between(a: tuple, b: tuple) -> float:
    """Flat-earth distance in km between two (lon, lat) points; good enough inside one country."""
    squeeze = math.cos(math.radians((a[1] + b[1]) / 2))
    return math.hypot((a[0] - b[0]) * squeeze, a[1] - b[1]) * KM_PER_DEGREE


def _inside(point: tuple, polygon: list) -> bool:
    x, y = point
    inside = False
    for (x0, y0), (x1, y1) in zip(polygon, polygon[1:] + polygon[:1]):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) / (y1 - y0) * (x1 - x0):
            inside = not inside
    return inside


def on_land(pais: dict, lon: float, lat: float) -> bool:
    """Is the point on the country's land (coast, land beyond the photo or island, and not on inner water)?"""
    if pais["agua"] and _inside((lon, lat), pais["agua"]):
        return False
    if pais["isla"]:
        cx, cy, rx, ry = pais["isla"]
        if ((lon - cx) / rx) ** 2 + ((lat - cy) / ry) ** 2 <= 1:
            return True
    return any(_inside((lon, lat), polygon) for polygon in [pais["costa"], *pais["land_beyond"]] if polygon)


def _point(x, donde: str) -> tuple:
    if not isinstance(x, (list, tuple)) or len(x) != 2 or not all(isinstance(n, (int, float)) and not isinstance(n, bool) for n in x):
        raise ViajeError(f"{donde}: cada posición es [longitud, latitud]")
    return float(x[0]), float(x[1])


def _life_item(item, places: dict, donde: str) -> dict:
    if not isinstance(item, dict):
        raise ViajeError(f"{donde}: cada cosa de `vida` es un mapa")
    drawing = item.get("dibujo")
    donde = f"{donde}/{drawing}"
    for key in ("dibujo", "nombre", "nombre_en", "dato", "dato_en"):
        if not isinstance(item.get(key), str) or not item[key].strip():
            raise ViajeError(f"{donde}: falta «{key}»")
    level = item.get("nivel")
    if level not in LIFE_MIN_KM:
        raise ViajeError(f"{donde}: nivel debe ser 1, 2 o 3")
    if item.get("reaccion") not in (None, *LIFE_REACTIONS):
        raise ViajeError(f"{donde}: reacción «{item['reaccion']}» desconocida")
    if item.get("sorpresa") not in (None, *LIFE_SURPRISES):
        raise ViajeError(f"{donde}: sorpresa «{item['sorpresa']}» desconocida")
    out = {k: item[k] for k in ("dibujo", "nombre", "nombre_en", "dato", "dato_en", "nivel", "reaccion", "sorpresa") if item.get(k)}
    if sum(k in item for k in ("lugar", "sobre", "escondites")) != 1:
        raise ViajeError(f"{donde}: lleva una sola de `lugar`, `sobre` o `escondites`")
    if "sobre" in item:   # it stands on a route place and takes the place of its drawing
        if item["sobre"] not in places:
            raise ViajeError(f"{donde}: el lugar «{item['sobre']}» no existe")
        out["sobre"] = item["sobre"]
        out["puntos"] = [places[item["sobre"]]]
    elif "escondites" in item:
        spots = item["escondites"]
        if not isinstance(spots, list) or len(spots) != LIFE_HIDEOUTS:
            raise ViajeError(f"{donde}: son {LIFE_HIDEOUTS} escondites")
        out["puntos"] = [_point(x, donde) for x in spots]
    else:
        out["puntos"] = [_point(item["lugar"], donde)]
    if "sobre" not in item:
        if item.get("en") not in ("tierra", "mar"):
            raise ViajeError(f"{donde}: `en` debe ser tierra o mar")
        out["en"] = item["en"]
    return out


def _life(crudo: list, pais: dict) -> list:
    """The country's `vida`, validated: known places, on land or sea as declared, and far enough from each other and from route places."""
    donde = f"{pais['pais']}.vida"
    places: dict = {pais["inicio"]["id"]: (pais["inicio"]["lon"], pais["inicio"]["lat"])}
    for route in pais["rutas"] + pais["grupo"]:
        for stop in route["paradas"]:
            places.setdefault(stop["id"], (stop["lon"], stop["lat"]))
    items = [_life_item(x, places, donde) for x in crudo]
    for i, item in enumerate(items):
        name = f"{donde}/{item['dibujo']}"
        for point in item["puntos"]:
            if "en" in item and on_land(pais, *point) != (item["en"] == "tierra"):
                raise ViajeError(f"{name}: {list(point)} no está en {item['en']}")
            for place, at in places.items():
                gap = km_between(point, at)
                if "sobre" not in item and gap < LIFE_MIN_KM[item["nivel"]]:
                    raise ViajeError(f"{name}: a {gap:.0f} km del lugar «{place}» (mínimo {LIFE_MIN_KM[item['nivel']]:.0f})")
            for other in items[:i]:
                needed = LIFE_MIN_KM[max(item["nivel"], other["nivel"])]   # both show from the deeper of the two levels
                gap = min(km_between(point, x) for x in other["puntos"])
                if gap < needed:
                    raise ViajeError(f"{name}: a {gap:.0f} km de «{other['dibujo']}» (mínimo {needed:.0f})")
    return items


def vida_del_dia(pais: dict, hoy: date) -> list:
    """What the screen gets as `mapa.vida` (country already in the person's language): no ids, and each hider in today's hideout."""
    out = []
    for item in pais.get("vida") or []:
        lon, lat = item["puntos"][hoy.toordinal() % len(item["puntos"])]
        thing = {"dibujo": item["dibujo"], "lon": lon, "lat": lat, "nivel": item["nivel"], "nombre": item["nombre"], "dato": item["dato"]}
        thing |= {k: item[k] for k in ("reaccion", "sorpresa") if k in item}
        if "sobre" in item:
            thing["sobre"] = True
        out.append(thing)
    return out


def validar(crudo: dict, pais: str) -> dict:
    """El país ya armado; truena con `ViajeError` si algo no cuadra (km crecientes, última parada = km de la ruta, ids únicos)."""
    if not isinstance(crudo, dict) or crudo.get("pais") != pais:
        raise ViajeError(f"{pais}: el archivo no declara pais: {pais}")
    ini = crudo.get("inicio")
    if not isinstance(ini, (list, tuple)) or len(ini) not in (5, 6):
        raise ViajeError(f"{pais}: inicio es [id, nombre, longitud, latitud, dibujo] (y, si quieres, su nombre en inglés)")
    out = {"pais": pais, "nombre": str(crudo.get("nombre") or pais), "corto": str(crudo.get("corto") or crudo.get("nombre") or pais),
           "nombre_en": str(crudo.get("nombre_en") or ""), "corto_en": str(crudo.get("corto_en") or ""),
           "variante": str(crudo.get("variante") or ""), "variante_en": str(crudo.get("variante_en") or ""),
           "inicio": {"id": _id_lugar(ini[0], f"{pais}.inicio"), "nombre": str(ini[1]), "nombre_en": str(ini[5]) if len(ini) == 6 and ini[5] else "",
                      "lon": float(ini[2]), "lat": float(ini[3]), "dibujo": str(ini[4])},
           "costa": [[float(x), float(y)] for x, y in crudo.get("costa") or []],
           "agua": [[float(x), float(y)] for x, y in crudo["agua"]] if crudo.get("agua") else None,
           "isla": list(crudo["isla"]) if crudo.get("isla") else None,
           # land outside the photo's coast, so that the explorer does not show sea where the country goes on
           "land_beyond": [[[float(x), float(y)] for x, y in polygon] for polygon in crudo.get("land_beyond") or []],
           "deco": list(crudo.get("deco") or []), "mar": list(crudo.get("mar") or [])}
    tipo = crudo.get("tipo", "region")
    if tipo not in TIPOS:
        raise ViajeError(f"{pais}: tipo «{tipo}» no es válido ({', '.join(TIPOS)})")
    out["tipo"] = tipo
    for clave in ("rutas", "grupo"):
        ids: set = set()
        out[clave] = [_ruta(r, ids, f"{pais}.{clave}") for r in crudo.get(clave) or []]
        if not out[clave]:
            raise ViajeError(f"{pais}: «{clave}» no tiene rutas")
        out[f"{clave}_caminata"] = [derivar_caminata(r) for r in out[clave]]   # separate lists: screens only list `rutas`/`grupo`
    puntos = crudo.get("puntos") or []
    if not isinstance(puntos, (list, tuple)):
        raise ViajeError(f"{pais}: puntos debe ser una lista de ids de lugar")
    lugares = {p["id"] for r in out["rutas"] + out["grupo"] for p in r["paradas"]}
    out["puntos"] = [_id_lugar(x, f"{pais}.puntos") for x in puntos]
    for x in out["puntos"]:
        if x not in lugares:
            raise ViajeError(f"{pais}.puntos: el lugar «{x}» no existe en ninguna ruta")
    if tipo == "camino" and len(out["puntos"]) < 4:
        raise ViajeError(f"{pais}.puntos: una zona tipo camino necesita al menos 4 puntos (la mascota es el 4.º)")
    if crudo.get("vida"):
        out["vida"] = _life(crudo["vida"], out)
    return out


def _en_idioma(x, idioma: str):
    """Copia de un país o ruta con `nombre` y `dato` en el idioma pedido; sin traducción queda el español. Recorre también paradas e inicio."""
    if isinstance(x, list):
        return [_en_idioma(y, idioma) for y in x]
    if not isinstance(x, dict):
        return x
    o = dict(x)
    if idioma != IDIOMA_BASE:
        for k in ("nombre", "dato", "corto", "variante"):
            if o.get(f"{k}_en"):
                o[k] = o[f"{k}_en"]
    for k in ("inicio", "paradas", "rutas", "grupo", "rutas_caminata", "grupo_caminata", "vida"):
        if k in o:
            o[k] = _en_idioma(o[k], idioma)
    return o


def variante_de(pais: dict, idioma: str) -> str:
    """«Camino Primitivo · desde Oviedo» (el subtítulo bajo el mapa); vacío en los países sin `variante`."""
    from dashboard import i18n
    if not pais.get("variante"):
        return ""
    return i18n.t("viaje.variante_desde", idioma, variante=pais["variante"], inicio=pais["inicio"]["nombre"])


_CACHE: dict = {}


def cargar(pais: str, idioma: str = IDIOMA_BASE) -> dict:
    """Lee y valida `viaje/<pais>.yaml` (una vez por proceso), con los textos en `idioma` (es por defecto; `en` si hay traducción)."""
    if pais not in PAISES:
        raise ViajeError(f"país desconocido: {pais}")
    idioma = idioma if idioma == "en" else IDIOMA_BASE
    if (pais, idioma) not in _CACHE:
        base = _CACHE.get((pais, IDIOMA_BASE))
        if base is None:
            base = _CACHE[(pais, IDIOMA_BASE)] = validar(yaml.safe_load((CARPETA / f"{pais}.yaml").read_text(encoding="utf-8")), pais)
        _CACHE[(pais, idioma)] = base if idioma == IDIOMA_BASE else _en_idioma(base, idioma)
    return _CACHE[(pais, idioma)]


def ruta_de(pais: str, ruta_id: str, grupo: bool = False, idioma: str = IDIOMA_BASE) -> dict | None:
    """La ruta con ese id (personal, o de grupo si `grupo`); None si no existe."""
    clave = ("grupo" if grupo else "rutas") + ("_caminata" if es_caminata(ruta_id) else "")
    return next((r for r in cargar(pais, idioma)[clave] if r["id"] == ruta_id), None)


def rutas_de_version(datos: dict, caminata: bool, grupo: bool = False) -> list:
    """Las rutas de un país ya cargado en una versión: las personales y, con `grupo`, también las de grupo que no repiten id."""
    sufijo = "_caminata" if caminata else ""
    rutas = list(datos["rutas" + sufijo])
    if grupo:
        rutas += [r for r in datos["grupo" + sufijo] if all(r["id"] != x["id"] for x in rutas)]
    return rutas


def buscar_ruta(ruta_id: str, grupo: bool = False) -> tuple[str, dict] | tuple[None, None]:
    """(país, ruta) de un id en cualquier país (los ids no se repiten entre países). Con `grupo` miran primero las de grupo y después las
    personales (un grupo puede elegir las dos). (None, None) si ya no existe."""
    for pais in PAISES:
        r = (ruta_de(pais, ruta_id, grupo=True) if grupo else None) or ruta_de(pais, ruta_id)
        if r is not None:
            return pais, r
    return None, None


def ciudades(idioma: str = IDIOMA_BASE) -> list:
    """Las ciudades con escenas: por país, la de inicio y los destinos de sus rutas (los lugares de paso no llevan escena; una vuelta
    completa termina donde empieza). Cada una: {id, nombre, dibujo, salida, llegada}, y cada escena con los datos que mostraría
    ({nombre del destino, km, dibujo}); las del regreso van de la ciudad al inicio. La usa /diseno."""
    muestra = lambda lugar, km: {"nombre": lugar["nombre"], "km": km, "dibujo": lugar["dibujo"]}
    ciudad = lambda c, a, b, km: {"id": c["id"], "nombre": c["nombre"], "dibujo": c["dibujo"], "salida": muestra(a, km), "llegada": muestra(b, km)}
    out = []
    for pais in PAISES:
        d = cargar(pais, idioma)
        inicio, destinos = d["inicio"], {}
        for r in d["rutas"] + d["grupo"]:
            fin = r["paradas"][-1]
            if fin["id"] != inicio["id"]:
                destinos.setdefault(fin["id"], (fin, r["km"]))   # la primera ruta que llega ahí
        primero, km = next(iter(destinos.values()))
        out.append(ciudad(inicio, primero, inicio, km))
        out += [ciudad(fin, inicio, fin, km) for fin, km in destinos.values()]
    return out


CON_CREDENCIAL = ("camino_primitivo",)   # las zonas con credencial del peregrino y Compostela en el pasaporte


def con_credencial(zona: str) -> bool:
    """¿El pasaporte de esta zona lleva credencial (hoy solo el Camino)?"""
    return zona in CON_CREDENCIAL


# ---- Vestuario (docs/PLAN_VESTUARIO.md): `viaje/vestuario/<zona>.yaml`, lo que el monito gana en cada lugar ----
RANURAS = ("cabeza", "cuello", "hombros", "torso", "pecho", "espalda", "cintura", "muneca", "pies", "mano")   # la única lista de ranuras (orden de elegir; el de pintar es `ORDEN` de site/vestuario.js, mismas ranuras: lo vigila tests/test_vestuario_sitio.py)
ID_COSA = re.compile(r"[a-z_]{3,16}")
MAX_FRASE = 100
_VESTUARIO: dict = {}


def _zona_de(pais: dict) -> tuple[set, list]:
    """(lugares de la zona sin la salida, rutas como listas de ids en orden) de un país ya validado."""
    rutas = [[p["id"] for p in r["paradas"]] for r in pais["rutas"] + pais["grupo"]]
    return {i for r in rutas for i in r} - {pais["inicio"]["id"]}, rutas


def validar_vestuario(crudo, zona: str, pais: dict) -> dict:
    """El vestuario de una zona ya armado: {zona, lugares {id de lugar: {cosa, ranura|None, sobre|None, dato, dato_en}} (en el orden del archivo),
    cosas {id de cosa: {lugar, ranura|None, sobre|None, orden}}}. `pais` es `cargar(zona)`. Truena con `ViajeError` (en español) si algo no cuadra."""
    donde = f"vestuario/{zona}"
    if not isinstance(crudo, dict) or not crudo:
        raise ViajeError(f"{donde}: el archivo debe ser un mapa de lugar -> cosa")
    lugares_zona, rutas = _zona_de(pais)
    lugares, cosas = {}, {}
    for orden, (lid, x) in enumerate(crudo.items()):
        _id_lugar(lid, donde)
        if lid not in lugares_zona:
            raise ViajeError(f"{donde}: el lugar «{lid}» no existe en la zona {zona} (o es su salida, que no da nada)")
        if not isinstance(x, dict):
            raise ViajeError(f"{donde}/{lid}: pide cosa, ranura (o sobre), dato y dato_en")
        cosa = x.get("cosa")
        if not isinstance(cosa, str) or not ID_COSA.fullmatch(cosa):
            raise ViajeError(f"{donde}/{lid}: «{cosa}» no es un id de cosa (3 a 16 letras minúsculas o guion bajo)")
        if cosa in cosas:
            raise ViajeError(f"{donde}/{lid}: la cosa «{cosa}» está repetida (también en {cosas[cosa]['lugar']})")
        ranura, sobre = x.get("ranura"), x.get("sobre")
        if (ranura is None) == (sobre is None):
            raise ViajeError(f"{donde}/{lid}: «{cosa}» lleva ranura o sobre, una de las dos (no ambas ni ninguna)")
        if ranura is not None and ranura not in RANURAS:
            raise ViajeError(f"{donde}/{lid}: la ranura «{ranura}» no es válida ({', '.join(RANURAS)})")
        for k in ("dato", "dato_en"):
            frase = x.get(k)
            if not isinstance(frase, str) or not frase.strip():
                raise ViajeError(f"{donde}/{lid}: falta {k}")
            if len(frase) > MAX_FRASE:
                raise ViajeError(f"{donde}/{lid}: {k} tiene {len(frase)} caracteres (máximo {MAX_FRASE})")
        lugares[lid] = {"cosa": cosa, "ranura": ranura, "sobre": sobre, "dato": x["dato"], "dato_en": x["dato_en"]}
        cosas[cosa] = {"lugar": lid, "ranura": ranura, "sobre": sobre, "orden": orden}
    faltan = sorted(lugares_zona - set(lugares))
    if faltan:
        raise ViajeError(f"{donde}: estos lugares no dan ninguna cosa: {', '.join(faltan)}")
    for cosa, c in cosas.items():
        if c["sobre"] is None:
            continue
        if c["sobre"] not in cosas:
            raise ViajeError(f"{donde}: «{cosa}» es mejora de «{c['sobre']}», que no está en la misma zona")
        base = cosas[c["sobre"]]["lugar"]
        for ruta in rutas:
            if c["lugar"] in ruta and (base not in ruta or ruta.index(base) > ruta.index(c["lugar"])):
                raise ViajeError(f"{donde}: «{cosa}» es mejora de «{c['sobre']}», pero en alguna ruta ({ruta[-1]}) no pasas antes por {base}")
    return {"zona": zona, "lugares": lugares, "cosas": cosas}


def vestuario(zona: str) -> dict:
    """El vestuario validado de una zona (una vez por proceso; ver `validar_vestuario`). Las cosas son únicas en TODAS las zonas."""
    if not _VESTUARIO:
        todas = {}
        for z in PAISES:
            crudo = yaml.safe_load((CARPETA / "vestuario" / f"{z}.yaml").read_text(encoding="utf-8"))
            todas[z] = validar_vestuario(crudo, z, cargar(z))
        vistas: dict = {}
        for z, v in todas.items():
            for cosa in v["cosas"]:
                if cosa in vistas:
                    raise ViajeError(f"vestuario: la cosa «{cosa}» está en las zonas {vistas[cosa]} y {z}")
                vistas[cosa] = z
        _VESTUARIO.update(todas)
    if zona not in _VESTUARIO:
        raise ViajeError(f"zona desconocida: {zona}")
    return _VESTUARIO[zona]


def catalogo_vestuario(idioma: str = IDIOMA_BASE) -> list:
    """Las cosas de cada zona para el probador de /diseno: [{zona, nombre, cosas: [{id, lugar, ranura, sobre}]}], las cosas en el orden del archivo."""
    out = []
    for zona in PAISES:
        d, v = cargar(zona, idioma), vestuario(zona)
        nombres = {p["id"]: p["nombre"] for r in d["rutas"] + d["grupo"] for p in r["paradas"]}
        cosas = sorted(v["cosas"].items(), key=lambda kv: kv[1]["orden"])
        out.append({"zona": zona, "nombre": d["nombre"], "cosas": [{"id": c, "lugar": nombres.get(x["lugar"], ""), "ranura": x["ranura"], "sobre": x["sobre"]} for c, x in cosas]})
    return out
