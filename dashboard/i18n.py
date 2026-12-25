"""Catálogo de textos es/en (como strings.xml). Los comparten el motor y la web.

`i18n/es.yaml` es la referencia; las claves son planas con puntos (`entrar.titulo`) y las variables van como `{nombre}`.
Una clave que falta en otro idioma cae a `es`; con ESTRICTO (pruebas) lanza KeyError.
"""
import re
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache
from pathlib import Path

import yaml

DIR = Path(__file__).parent.parent / "i18n"
DEFECTO = "es"
ESTRICTO = False
_VARS = re.compile(r"\{(\w+)\}")


@lru_cache(maxsize=None)
def _idiomas() -> tuple[str, ...]:
    return tuple(sorted(p.stem for p in DIR.glob("*.yaml")))


def idiomas() -> list[str]:
    """Los idiomas con catálogo. El disco se mira una vez (`t()` lo pregunta en cada texto); cada llamada da su propia lista."""
    return list(_idiomas())


@lru_cache(maxsize=None)
def cargar(idioma: str) -> dict:
    p = DIR / f"{idioma}.yaml"
    if not p.exists():
        return {}
    return {str(k): str(v) for k, v in (yaml.safe_load(p.read_text(encoding="utf-8")) or {}).items()}


def variables(texto: str) -> set[str]:
    return set(_VARS.findall(texto))


def t(clave: str, idioma: str = DEFECTO, **vars) -> str:
    cat = cargar(idioma if idioma in _idiomas() else DEFECTO)
    texto = cat.get(clave)
    if texto is None:
        if ESTRICTO:
            raise KeyError(f"falta la clave {clave!r} en i18n/{idioma}.yaml")
        texto = cargar(DEFECTO).get(clave, clave)
    if "{u}" in texto:
        vars = _con_unidad(vars)
    return texto.format_map(_Seguro(vars)) if vars or "{" in texto else texto


DISTANCIAS = ("km", "total", "pp", "guardados")   # variables of a catalog text that are distances (km in, the person's unit out)
_UNIDAD: ContextVar[str] = ContextVar("unidad_distancia", default="km")


def _con_unidad(vars: dict) -> dict:
    """A text with `{u}` carries a distance. Without `u` in `vars` the caller passes kilometers and they come out in the unit of
    `usar_unidad` (km by default); with `u` the numbers are already in that unit and only the label is filled."""
    from . import unidades   # late: unidades is pure and tiny, but i18n must stay importable on its own
    if "u" in vars:
        return vars
    unidad = unidades.normalize(_UNIDAD.get())
    fuera = {**vars, "u": unidades.label(unidad)}
    for nombre in DISTANCIAS if unidad != "km" else ():
        if nombre in fuera:
            try:
                fuera[nombre] = unidades.text(float(fuera[nombre]), unidad)
            except (TypeError, ValueError):
                pass   # not a number (a placeholder like «{km}»): left as it is
    return fuera


def unidad() -> str:
    """The distance unit in course (km unless `usar_unidad` is open)."""
    return _UNIDAD.get()


@contextmanager
def usar_unidad(unidad: str | None):
    """The distance unit of whoever reads the texts built inside (a push for one person): `t` converts the km of a `{u}` text."""
    token = _UNIDAD.set(unidad if unidad in ("km", "mi") else "km")
    try:
        yield
    finally:
        _UNIDAD.reset(token)


class _Seguro(dict):
    def __missing__(self, k):
        return "{" + k + "}"


def elegir(accept_language: str | None) -> str | None:
    """Primer idioma de la cabecera Accept-Language que tengamos (por orden de q); None si ninguno."""
    if not accept_language:
        return None
    disponibles = set(idiomas())
    pares = []
    for i, parte in enumerate(accept_language.split(",")):
        tag, _, q = parte.strip().partition(";q=")
        try:
            peso = float(q) if q else 1.0
        except ValueError:
            peso = 0.0
        pares.append((-peso, i, tag.strip().lower().split("-")[0]))
    for _, _, base in sorted(pares):
        if base in disponibles:
            return base
    return None


PREFIJO_SITIO = "sitio."


def catalogo_sitio(idioma: str) -> dict:
    """Las claves `sitio.*` de un idioma (lo que usa el JS del sitio); lo que falte se completa con `es`."""
    base = {k: v for k, v in cargar(DEFECTO).items() if k.startswith(PREFIJO_SITIO)}
    if idioma not in idiomas():
        return base
    return {**base, **{k: v for k, v in cargar(idioma).items() if k.startswith(PREFIJO_SITIO)}}


def escribir_json(destino: Path) -> None:
    """Escribe <destino>/<idioma>.json con `catalogo_sitio` de cada idioma."""
    import json
    destino.mkdir(parents=True, exist_ok=True)
    for idioma in idiomas():
        (destino / f"{idioma}.json").write_text(
            json.dumps(catalogo_sitio(idioma), ensure_ascii=False, indent=0, sort_keys=True) + "\n", encoding="utf-8")


# Idioma "en curso" del cálculo (motor): build.build() lo fija y las funciones puras piden sus textos con `tt()` sin pasar
# el idioma por cada firma. Es un ContextVar: cada petición de la web (hilo/tarea) tiene el suyo.
_ACTUAL: ContextVar[str] = ContextVar("idioma_motor", default=DEFECTO)


@contextmanager
def usar(idioma: str | None):
    token = _ACTUAL.set(idioma if idioma in idiomas() else DEFECTO)
    try:
        yield
    finally:
        _ACTUAL.reset(token)


def actual() -> str:
    return _ACTUAL.get()


def tt(clave: str, **vars) -> str:
    """Texto del catálogo en el idioma en curso del cálculo."""
    return t(clave, _ACTUAL.get(), **vars)


def csv(clave: str) -> list[str]:
    """Una clave del catálogo que guarda una lista separada por comas (días, meses) como lista."""
    return tt(clave).split(",")


def lista(items: list, idioma: str | None = None) -> str:
    """['a', 'b', 'c'] -> 'a, b y c' / 'a, b and c'."""
    items = list(items)
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + " " + t("motor.y", idioma or _ACTUAL.get()) + " " + items[-1]
