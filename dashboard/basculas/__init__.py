"""InBody: catálogo de claves, un solo acomodo de la hoja (`inbody.yaml`) y la etiqueta de la báscula.

El modelo («InBody 270», «Tanita BC-418») es solo un texto corto guardado en `bascula`; todas las InBody se leen y se pintan
igual. Los .yaml se leen con ruta relativa a este paquete (el Dockerfile copia `dashboard/`). Una clave del catálogo nunca se
renombra: está guardada en la base. Sin I/O de red.
"""
import re
from functools import lru_cache
from pathlib import Path

import yaml

DIR = Path(__file__).parent
MAX_ETIQUETA = 40
# ids guardados antes de que `bascula` fuera una etiqueta (None = sin etiqueta)
IDS_VIEJOS = {"inbody120": "InBody 120", "570": "InBody 570", "generica": None, "no_reconocida": None}


def _yaml(nombre: str) -> dict:
    return yaml.safe_load((DIR / nombre).read_text(encoding="utf-8")) or {}


@lru_cache(maxsize=None)
def catalogo() -> dict:
    """{"segmentos": [...], "claves": {clave: {unidad, rango [lo, hi], entero, etiquetas {en, es}}}}."""
    return _yaml("catalogo.yaml")


@lru_cache(maxsize=None)
def acomodo() -> dict:
    """{"campos": [{clave, rango, pct, grupo}], "grupos": [...]}: el único acomodo de la hoja."""
    return _yaml("inbody.yaml")


@lru_cache(maxsize=None)
def barras() -> dict:
    """{clave: fila} de todas las barras del acomodo (`id`, `escala`, `normal`...), con `grupo` = id de su grupo."""
    return {f["clave"]: {**f, "grupo": g["id"]} for g in acomodo()["grupos"] if g["tipo"] == "barras" for f in g["filas"]}


def limpiar_bascula(texto) -> str | None:
    """La etiqueta de báscula limpia: solo letras, números, espacio, punto, diagonal y guion; máx. `MAX_ETIQUETA`. None si no
    queda ninguna letra ni número (o no es texto)."""
    if not isinstance(texto, str):
        return None
    t = "".join(c if c.isalnum() or c in ".-/" else (" " if c.isspace() else "") for c in texto)
    t = " ".join(t.split())[:MAX_ETIQUETA].strip()
    return t if any(c.isalnum() for c in t) else None


def etiqueta(valor) -> str | None:
    """La etiqueta de lo que hay en `bascula`: un id viejo se traduce; lo demás se limpia."""
    if isinstance(valor, int) and not isinstance(valor, bool):
        valor = str(valor)
    if isinstance(valor, str) and valor.strip() in IDS_VIEJOS:
        return IDS_VIEJOS[valor.strip()]
    return limpiar_bascula(valor)


def modelo_a_etiqueta(texto) -> str | None:
    """El modelo como lo escribe una hoja o un CSV («570», «InBody270», «Tanita 9») como etiqueta: los de InBody, normalizados."""
    t = limpiar_bascula(str(texto)) if texto is not None else None
    if t is None:
        return None
    m = re.fullmatch(r"(?:inbody[ .\-]*)?(\d{3}[a-z]?)", t, re.I)
    return f"InBody {m[1].upper()}" if m else t


def es_inbody(etq) -> bool:
    return isinstance(etq, str) and etq.strip().casefold().startswith("inbody")
