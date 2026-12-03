"""InBody: catálogo de claves, un solo acomodo de la hoja (`inbody.yaml`) y la etiqueta de la báscula.

El modelo («InBody 270», «Tanita BC-418») es solo un texto corto guardado en `bascula`; todas las InBody se leen y se pintan
igual. Los .yaml se leen con ruta relativa a este paquete (el Dockerfile copia `dashboard/`). Una clave del catálogo nunca se
renombra: está guardada en la base. Sin I/O de red.
"""
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

import yaml

DIR = Path(__file__).parent
MAX_ETIQUETA = 40
MAX_NOMBRE = 40   # largo máximo del nombre de un dato que el catálogo no conoce
# nombres que nunca se anotan como dato desconocido: datos de la persona o del aparato, e impedancias (no se guardan)
_NO_SON_DATOS = {"id", "user id", "age", "edad", "gender", "sex", "sexo", "genero", "date", "fecha", "time", "hora", "test date",
                 "test date / time", "height", "estatura", "measurement device", "dispositivo", "device", "equipment", "equipo",
                 "model", "modelo", "phone", "telefono", "email", "correo", "birthday", "birthdate", "date of birth"}
_PARTES_FUERA = ("impedanc", "reactanc", "name", "nombre", "@")
_VALOR = re.compile(r"(?<![^\W_])[-+]?\d+(?:[.,]\d+)?\s*(?:(?:kg|lbs?|kcal|cm|l|in|ft)(?![^\W\d_])|%)?(?![^\W_])|\d+[.,]\d+", re.I)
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


def _plano(texto: str) -> str:
    """Sin unidad entre paréntesis, acentos, mayúsculas ni espacios de más: para comparar nombres de datos."""
    t = unicodedata.normalize("NFKD", re.sub(r"\([^()]*\)", " ", texto)).encode("ascii", "ignore").decode().casefold()
    return " ".join(t.split()).strip(" .")


@lru_cache(maxsize=None)
def _etiquetas_planas() -> frozenset:
    return frozenset(_plano(e) for k, d in catalogo()["claves"].items()
                     for e in [k, *(x for lista in (d.get("etiquetas") or {}).values() for x in lista)])


def nombres_desconocidos(nombres, maximo: int) -> list[str]:
    """Los nombres de datos que el catálogo no conoce, listos para guardar: solo el nombre (se quita lo que siga a `:` o `=`,
    la unidad entre paréntesis y cualquier número suelto), recortado a `MAX_NOMBRE`, sin repetidos, máx. `maximo`. Fuera lo
    que sea de la persona o del aparato, las impedancias y lo que el catálogo ya conoce."""
    out, vistos = [], set()
    for n in nombres if isinstance(nombres, (list, tuple)) else []:
        if not isinstance(n, str):
            continue
        t = re.sub(r"[\x00-\x1f\x7f]+", " ", n)
        t = re.sub(r"\([^()]*\)", " ", re.split(r"[:=]", t)[0])
        t = " ".join(_VALOR.sub(" ", t).split()).strip(" .,;-/~()")[:MAX_NOMBRE].strip()
        p = _plano(t)
        if (not any(c.isalpha() for c in t) or p in vistos or p in _NO_SON_DATOS or p in _etiquetas_planas()
                or any(x in p or x in t for x in _PARTES_FUERA)):
            continue
        vistos.add(p)
        out.append(t)
        if len(out) >= maximo:
            break
    return out


def es_inbody(etq) -> bool:
    return isinstance(etq, str) and etq.strip().casefold().startswith("inbody")
