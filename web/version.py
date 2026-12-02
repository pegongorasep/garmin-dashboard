"""Archivos con versión: `/app.js?v=<10 hex>`, donde la versión es el hash del CONTENIDO de ese archivo (no la del deploy).
Solo .js y .css que la web ya sirve (`site/` por `ESTATICOS_SITE`, `web/estaticos/`). La memoria es por (ruta, mtime_ns, tamaño):
en local un archivo editado cambia de versión sin reiniciar. Solo con la versión correcta el archivo se guarda para siempre
(`_cabeceras` en `app.py`); con otra o sin ella, `no-store`."""
import hashlib
import re

from . import ROOT
from .config import WEB

_MEMORIA: dict[str, tuple[tuple, str]] = {}
_ES_VERSION = re.compile(r"[0-9a-f]{10}")
_ATRIBUTO = re.compile(r'(href|src)="/?([\w.-]+\.(?:css|js))"')
ESTATICOS_WEB = WEB / "estaticos"


def _archivo(ruta: str):
    """El archivo en disco de una ruta versionable, o None (fuera de la lista, otra extensión, `..`)."""
    from .sitio import ESTATICOS_SITE   # import tardío: sitio importa este módulo
    if not ruta.startswith("/") or not ruta.endswith((".js", ".css")) or ".." in ruta or "\\" in ruta or "//" in ruta:
        return None
    if ruta.startswith("/estaticos/"):
        nombre = ruta[len("/estaticos/"):]
        base = ESTATICOS_WEB
    else:
        nombre = ruta[1:]
        base = ROOT / "site"
        if nombre not in ESTATICOS_SITE or nombre == "sw.js":   # sw.js lleva URL fija
            return None
    if not nombre or "/" in nombre:
        return None
    arch = base / nombre
    return arch if arch.is_file() else None


def version_de(ruta: str) -> str | None:
    """Los 10 primeros hex del sha256 del contenido, o None si la ruta no lleva versión."""
    arch = _archivo(ruta)
    if arch is None:
        return None
    est = arch.stat()
    sello = (est.st_mtime_ns, est.st_size)
    previa = _MEMORIA.get(ruta)
    if previa is None or previa[0] != sello:   # una sola entrada por ruta (sin recorrer ni borrar: hay varios hilos)
        previa = _MEMORIA[ruta] = (sello, hashlib.sha256(arch.read_bytes()).hexdigest()[:10])
    return previa[1]


def con_version(ruta: str) -> str:
    """`/app.js` -> `/app.js?v=abcdef0123`; lo que no lleva versión vuelve igual."""
    v = version_de(ruta)
    return f"{ruta}?v={v}" if v else ruta


def es_version_buena(ruta: str, v: str | None) -> bool:
    return bool(v) and _ES_VERSION.fullmatch(v) is not None and v == version_de(ruta)


_VERSION_SW = re.compile(r'const VERSION = "(v\d+)"')
_APP: dict[str, tuple[tuple, str]] = {}


def version_app() -> str:
    """El número de la app («v186»): el `VERSION` de `site/sw.js`, el mismo que hace ofrecer la actualización. Vacío si no se lee."""
    arch = ROOT / "site" / "sw.js"
    try:
        est = arch.stat()
    except OSError:
        return ""
    sello = (est.st_mtime_ns, est.st_size)
    previa = _APP.get("v")
    if previa is None or previa[0] != sello:
        m = _VERSION_SW.search(arch.read_text())
        previa = _APP["v"] = (sello, m[1] if m else "")
    return previa[1]


def versionar_html(html: str) -> str:
    """Pone versión a cada `href`/`src` de un .js o .css de `site/` en el HTML de `site/` (rutas relativas o absolutas)."""
    return _ATRIBUTO.sub(lambda m: f'{m[1]}="{con_version("/" + m[2])}"', html)
