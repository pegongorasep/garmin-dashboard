"""`POST /api/error`: los errores de JS de los teléfonos (los manda `site/errores.js` con sendBeacon) a Cloud Logging.

Un renglón por error con `registro.renglon` (evento `js`): usuario (id interno, si hay sesión), versión de la app (la del servidor),
archivo, línea, columna, pantalla y mensaje saneado (recortado, dígitos vueltos N, solo caracteres seguros). Sin CSRF (es un
beacon); cuerpo máximo 2 KB; tope por remitente. Responde 204 siempre y nunca lanza. No toca la base salvo para leer el usuario.
"""
import json
import re
import threading
import time

from fastapi import APIRouter, Request
from fastapi.responses import Response

from . import auth, registro, version
from .deps import cuerpo
from .sitio import ESTATICOS_SITE

router = APIRouter()
MAX_CUERPO = 2048
POR_MINUTO = 30
_TOPE_REMITENTES = 2000
PANTALLAS = ("hoy", "plan", "progreso", "juntos", "monito", "viaje", "aprende", "ayuda", "cuerpo")
_FUERA = re.compile(r"[^A-Za-z0-9_ .,:;'\"()\[\]{}<>=!?/+-]")
_DIGITOS = re.compile(r"\d+")
_candado = threading.Lock()
_ventanas: dict[str, list[float]] = {}   # remitente -> instantes (monotónicos) del último minuto


def _remitente(request: Request) -> str:
    sesion = request.cookies.get(auth.COOKIE_SESION)
    if sesion:
        return "s:" + auth.hash_token(sesion)
    ip = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or (request.client.host if request.client else "")
    return "i:" + ip


def dentro_del_tope(llave: str, reloj=time.monotonic) -> bool:
    """Cuenta este envío; False si el remitente ya mandó `POR_MINUTO` en el último minuto."""
    ahora = reloj()
    with _candado:
        if len(_ventanas) >= _TOPE_REMITENTES and llave not in _ventanas:
            for k in [k for k, v in _ventanas.items() if not v or v[-1] < ahora - 60]:
                del _ventanas[k]
            if len(_ventanas) >= _TOPE_REMITENTES:
                _ventanas.clear()
        v = [t for t in _ventanas.get(llave, ()) if t > ahora - 60]
        if len(v) >= POR_MINUTO:
            _ventanas[llave] = v
            return False
        v.append(ahora)
        _ventanas[llave] = v
        return True


def limpiar_mensaje(m) -> str:
    return _FUERA.sub("", _DIGITOS.sub("N", str(m)[:300])).strip()[:160]


def _campos(c: dict) -> dict:
    archivo = c.get("archivo")
    pantalla = c.get("pantalla")
    return {"archivo": archivo if archivo in ESTATICOS_SITE else "otro",
            "linea": c.get("linea"), "columna": c.get("columna"),
            "pantalla": pantalla if pantalla in PANTALLAS else "otra",
            "version": version.version_app(), "mensaje": limpiar_mensaje(c.get("mensaje", ""))}


@router.post("/api/error", status_code=204)
def error_de_js(request: Request):
    try:
        if not dentro_del_tope(_remitente(request)):
            return Response(status_code=204)
        largo = request.headers.get("content-length")
        if largo is not None and largo.isdigit() and int(largo) > MAX_CUERPO:
            return Response(status_code=204)
        crudo = cuerpo(request)
        if len(crudo) > MAX_CUERPO:
            return Response(status_code=204)
        c = json.loads(crudo)
        if not isinstance(c, dict):
            return Response(status_code=204)
        usuario = None
        if request.cookies.get(auth.COOKIE_SESION):
            db = request.app.state.sesiones()
            try:
                u = auth.usuario_de_sesion(db, request.cookies.get(auth.COOKIE_SESION))
                usuario = u.id if u else None
            finally:
                db.close()
        registro.renglon("WARNING", "js: error en el teléfono", usuario, _campos(c), {"event_name": "js"})
    except Exception:   # noqa: BLE001  anotar nunca tumba nada
        pass
    return Response(status_code=204)
