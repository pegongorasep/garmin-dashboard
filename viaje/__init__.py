"""Rutas de «Tu viaje» como datos: `viaje/<pais>.yaml`. Agregar una ruta = editar ese archivo (y su prueba de distancias)."""
from pathlib import Path

import yaml

CARPETA = Path(__file__).parent
PAISES = ("yucatan",)   # V6 agrega "holanda"


class ViajeError(ValueError):
    """El archivo de un país está mal armado (mensaje en español)."""


def _parada(p, donde: str) -> dict:
    if not isinstance(p, (list, tuple)) or len(p) != 5:
        raise ViajeError(f"{donde}: cada parada es [nombre, longitud, latitud, km, dibujo]")
    nombre, lon, lat, km, dibujo = p
    if not all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (lon, lat, km)):
        raise ViajeError(f"{donde}: longitud, latitud y km de «{nombre}» deben ser números")
    if km <= 0:
        raise ViajeError(f"{donde}: el km de «{nombre}» debe ser mayor que 0")
    return {"nombre": str(nombre), "lon": float(lon), "lat": float(lat), "km": float(km), "dibujo": str(dibujo)}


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
    return {"id": rid, "nombre": str(r.get("nombre") or rid), "km": float(km), "paradas": paradas, "dato": str(r.get("dato") or "")}


def validar(crudo: dict, pais: str) -> dict:
    """El país ya armado; truena con `ViajeError` si algo no cuadra (km crecientes, última parada = km de la ruta, ids únicos)."""
    if not isinstance(crudo, dict) or crudo.get("pais") != pais:
        raise ViajeError(f"{pais}: el archivo no declara pais: {pais}")
    ini = crudo.get("inicio")
    if not isinstance(ini, (list, tuple)) or len(ini) != 4:
        raise ViajeError(f"{pais}: inicio es [nombre, longitud, latitud, dibujo]")
    out = {"pais": pais, "nombre": str(crudo.get("nombre") or pais), "corto": str(crudo.get("corto") or crudo.get("nombre") or pais),
           "inicio": {"nombre": str(ini[0]), "lon": float(ini[1]), "lat": float(ini[2]), "dibujo": str(ini[3])},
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


_CACHE: dict = {}


def cargar(pais: str) -> dict:
    """Lee y valida `viaje/<pais>.yaml` (una vez por proceso)."""
    if pais not in PAISES:
        raise ViajeError(f"país desconocido: {pais}")
    if pais not in _CACHE:
        _CACHE[pais] = validar(yaml.safe_load((CARPETA / f"{pais}.yaml").read_text(encoding="utf-8")), pais)
    return _CACHE[pais]


def ruta_de(pais: str, ruta_id: str, grupo: bool = False) -> dict | None:
    """La ruta con ese id (personal, o de grupo si `grupo`); None si no existe."""
    return next((r for r in cargar(pais)["grupo" if grupo else "rutas"] if r["id"] == ruta_id), None)
