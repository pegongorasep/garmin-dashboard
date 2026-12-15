"""Rutas de «Tu viaje» como datos: `viaje/<pais>.yaml`. Agregar una ruta = editar ese archivo (y su prueba de distancias).
Cada lugar (paradas y ciudad de salida) lleva un `id` fijo: el mismo en todas las rutas; nunca se cambia (está en la base)."""
import re
from pathlib import Path

import yaml

CARPETA = Path(__file__).parent
PAISES = ("yucatan", "holanda", "camino_primitivo")   # el primero es el que se ve si nadie ha elegido
IDIOMA_BASE = "es"   # los textos del yaml están en español; `nombre_en` y `dato_en` son opcionales (sin ellos, sale el español)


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
           "deco": list(crudo.get("deco") or []), "mar": list(crudo.get("mar") or [])}
    for clave in ("rutas", "grupo"):
        ids: set = set()
        out[clave] = [_ruta(r, ids, f"{pais}.{clave}") for r in crudo.get(clave) or []]
        if not out[clave]:
            raise ViajeError(f"{pais}: «{clave}» no tiene rutas")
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
    for k in ("inicio", "paradas", "rutas", "grupo"):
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
    return next((r for r in cargar(pais, idioma)["grupo" if grupo else "rutas"] if r["id"] == ruta_id), None)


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


OBJETOS = ("torta", "jipi", "gorro", "cubo", "waffle", "gorra", "muneca")   # los dibujos que sabe pintar site/corredor.js
DONDE = ("cabeza", "mano")
_OBJETOS: dict = {}


def objetos() -> dict:
    """`viaje/objetos.yaml` validado (una vez por proceso): {id de lugar: {objeto, donde, dato, dato_en}}."""
    if not _OBJETOS:
        crudo = yaml.safe_load((CARPETA / "objetos.yaml").read_text(encoding="utf-8")) or {}
        for lid, x in crudo.items():
            _id_lugar(lid, "objetos")
            if isinstance(x, dict) and "pieza" in x:
                continue   # las piezas acumulables se leen con `piezas()`
            if not isinstance(x, dict) or x.get("objeto") not in OBJETOS or x.get("donde") not in DONDE or not x.get("dato"):
                raise ViajeError(f"objetos/{lid}: pide objeto ({', '.join(OBJETOS)}), donde (cabeza|mano) y dato")
            _OBJETOS[lid] = {"objeto": x["objeto"], "donde": x["donde"], "dato": str(x["dato"]), "dato_en": str(x.get("dato_en") or "")}
    return _OBJETOS


PIEZAS = ("baston", "botas", "mochila", "calabaza", "sombrero", "capa", "concha", "concha_oro")   # las que sabe pintar site/corredor.js
_PIEZAS: dict = {}


def piezas() -> dict:
    """Las piezas acumulables de `viaje/objetos.yaml` (una vez por proceso): {id de lugar: {pieza, dato, dato_en}}, en el orden del archivo."""
    if not _PIEZAS:
        crudo = yaml.safe_load((CARPETA / "objetos.yaml").read_text(encoding="utf-8")) or {}
        for lid, x in crudo.items():
            if isinstance(x, dict) and "pieza" in x:
                _id_lugar(lid, "objetos")
                if x["pieza"] not in PIEZAS or not x.get("dato"):
                    raise ViajeError(f"objetos/{lid}: pieza ({', '.join(PIEZAS)}) y dato")
                _PIEZAS[lid] = {"pieza": x["pieza"], "dato": str(x["dato"]), "dato_en": str(x.get("dato_en") or "")}
    return _PIEZAS


def con_piezas(pais: str) -> bool:
    """¿Las piezas se suman en este país? Sí si alguno de sus lugares da una pieza (hoy solo el Camino)."""
    d = cargar(pais)
    ids = {p["id"] for r in d["rutas"] + d["grupo"] for p in r["paradas"]}
    return bool(ids & set(piezas()))


def paso_de(ruta: dict, km: float, idioma: str = IDIOMA_BASE) -> dict | None:
    """Lo que el monito lleva con `km` avanzados en `ruta` (vista en su sentido): el último lugar de en medio ya cruzado que tenga entrada en
    `objetos.yaml`. -> {objeto, donde, dato, lugar} o None (aún no cruza ninguno; el destino no cuenta)."""
    todos, sumas = objetos(), piezas()
    for p in reversed(ruta["paradas"][:-1]):
        if p["km"] <= km + 1e-6 and p["id"] in sumas:   # una pieza: `objeto` es su nombre y `donde` «pieza» (solo para el globito)
            o = sumas[p["id"]]
            return {"lugar": p["id"], "objeto": o["pieza"], "donde": "pieza", "dato": o["dato_en"] if idioma == "en" and o["dato_en"] else o["dato"]}
        if p["km"] <= km + 1e-6 and p["id"] in todos:
            o = todos[p["id"]]
            dato = o["dato_en"] if idioma == "en" and o["dato_en"] else o["dato"]
            return {"lugar": p["id"], "objeto": o["objeto"], "donde": o["donde"], "dato": dato}
    return None


def paso_publico(ruta: dict, km: float, idioma: str = IDIOMA_BASE) -> dict | None:
    """Lo de `paso_de` que sale por la web (`ui.viaje.paso`, `/api/viaje`): sin el id del lugar, que nunca sale en un data.json."""
    paso = paso_de(ruta, km, idioma)
    return {k: paso[k] for k in ("objeto", "donde", "dato")} if paso else None


def catalogo_objetos(idioma: str = IDIOMA_BASE) -> list:
    """Lo que el monito lleva de cada ciudad de en medio, para /diseno: [{id, lugar, pais, objeto, donde, dato, tarjeta}] en el orden de
    `objetos.yaml`. `tarjeta` = lo que necesita la tarjeta de Hoy de la primera ruta personal que pasa por ahí (en el km justo después de cruzar el
    lugar): {ruta, total, km, lugares[{nombre, km, dibujo}], falta {lugar, km}}; None si ninguna ruta personal pasa por ese lugar."""
    nombres, tarjetas = {}, {}
    for pais in PAISES:
        d = cargar(pais, idioma)
        for r in d["rutas"] + d["grupo"]:
            for p in r["paradas"]:
                nombres.setdefault(p["id"], (p["nombre"], d["corto"]))
        for r in d["rutas"]:
            lugares = [{"nombre": d["inicio"]["nombre"], "km": 0, "dibujo": d["inicio"]["dibujo"]}] + [
                {"nombre": p["nombre"], "km": p["km"], "dibujo": p["dibujo"]} for p in r["paradas"]]
            for k, p in enumerate(r["paradas"][:-1]):
                sigue = r["paradas"][k + 1]
                km = round(p["km"] + min(2.0, (sigue["km"] - p["km"]) / 3), 1)
                tarjetas.setdefault(p["id"], {"ruta": r["nombre"], "total": r["km"], "km": km, "lugares": lugares,
                                              "falta": {"lugar": sigue["nombre"], "km": round(sigue["km"] - km, 1)}})
    return [{"id": lid, "lugar": nombres.get(lid, (lid, ""))[0], "pais": nombres.get(lid, (lid, ""))[1], "objeto": o["objeto"], "donde": o["donde"],
             "dato": o["dato_en"] if idioma == "en" and o["dato_en"] else o["dato"], "tarjeta": tarjetas.get(lid)} for lid, o in objetos().items()]


# ---- Vestuario (docs/PLAN_VESTUARIO.md): `viaje/vestuario/<zona>.yaml`, lo que el monito gana en cada lugar ----
RANURAS = ("cabeza", "cuello", "hombros", "torso", "pecho", "espalda", "cintura", "muneca", "pies", "mano")   # en el orden en que se pinta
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
