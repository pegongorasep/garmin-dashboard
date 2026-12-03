"""Básculas de bioimpedancia: catálogo de claves y un template por báscula (genérica, InBody 120, InBody 570).

Los .yaml se leen con ruta relativa a este paquete (el Dockerfile copia `dashboard/`). Una clave del catálogo nunca se
renombra: está guardada en la base. Agregar una báscula = un archivo de template + un ejemplo + su prueba. Sin I/O de red.
"""
from functools import lru_cache
from pathlib import Path

import yaml

DIR = Path(__file__).parent
GENERICA = "generica"
NO_RECONOCIDA = "no_reconocida"   # id que se guarda cuando no se reconoce el formato; se lee con el template genérico


def _yaml(nombre: str) -> dict:
    return yaml.safe_load((DIR / nombre).read_text(encoding="utf-8")) or {}


@lru_cache(maxsize=None)
def catalogo() -> dict:
    """{"segmentos": [...], "claves": {clave: {unidad, rango [lo, hi], entero, etiquetas {en, es}}}}."""
    return _yaml("catalogo.yaml")


@lru_cache(maxsize=None)
def templates() -> dict:
    """{id: template} de todos los templates (cualquier .yaml del paquete con `id`, menos el catálogo)."""
    out = {}
    for p in sorted(DIR.glob("*.yaml")):
        if p.name != "catalogo.yaml":
            t = _yaml(p.name)
            out[str(t["id"])] = t
    return out


def template(id_) -> dict | None:
    """El template de una báscula; None si no existe (`no_reconocida` y los ids raros no tienen)."""
    return templates().get(str(id_)) if id_ else None


def template_de(med: dict) -> dict:
    """El template con que se lee una medición: el de su `bascula`, o el genérico."""
    return template((med or {}).get("bascula")) or templates()[GENERICA]
