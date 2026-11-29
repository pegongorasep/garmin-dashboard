"""Rutas de «Tu viaje» como datos: `viaje/<pais>.yaml`. Agregar una ruta = editar ese archivo (y su prueba de distancias)."""
from pathlib import Path

import yaml

CARPETA = Path(__file__).parent
PAISES = ("yucatan", "holanda")   # el primero es el que se ve si nadie ha elegido
IDIOMA_BASE = "es"   # los textos del yaml están en español; `nombre_en` y `dato_en` son opcionales (sin ellos, sale el español)


class ViajeError(ValueError):
    """El archivo de un país está mal armado (mensaje en español)."""


def _parada(p, donde: str) -> dict:
    if not isinstance(p, (list, tuple)) or len(p) not in (5, 6):
        raise ViajeError(f"{donde}: cada parada es [nombre, longitud, latitud, km, dibujo] (y, si quieres, su nombre en inglés)")
    nombre, lon, lat, km, dibujo = p[:5]
    if not all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (lon, lat, km)):
        raise ViajeError(f"{donde}: longitud, latitud y km de «{nombre}» deben ser números")
    if km <= 0:
        raise ViajeError(f"{donde}: el km de «{nombre}» debe ser mayor que 0")
    return {"nombre": str(nombre), "nombre_en": str(p[5]) if len(p) == 6 and p[5] else "", "lon": float(lon), "lat": float(lat), "km": float(km),
            "dibujo": str(dibujo)}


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
    if not isinstance(ini, (list, tuple)) or len(ini) not in (4, 5):
        raise ViajeError(f"{pais}: inicio es [nombre, longitud, latitud, dibujo] (y, si quieres, su nombre en inglés)")
    out = {"pais": pais, "nombre": str(crudo.get("nombre") or pais), "corto": str(crudo.get("corto") or crudo.get("nombre") or pais),
           "nombre_en": str(crudo.get("nombre_en") or ""), "corto_en": str(crudo.get("corto_en") or ""),
           "inicio": {"nombre": str(ini[0]), "nombre_en": str(ini[4]) if len(ini) == 5 and ini[4] else "", "lon": float(ini[1]), "lat": float(ini[2]),
                      "dibujo": str(ini[3])},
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
        for k in ("nombre", "dato", "corto"):
            if o.get(f"{k}_en"):
                o[k] = o[f"{k}_en"]
    for k in ("inicio", "paradas", "rutas", "grupo"):
        if k in o:
            o[k] = _en_idioma(o[k], idioma)
    return o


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
