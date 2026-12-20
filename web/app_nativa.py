"""Login para las apps nativas (Android/iOS): JSON, sin CSRF ni cookies. Devuelven el mismo valor de sesión que la cookie.
Contrato: docs/REQUISITOS_NATIVA.md §8."""
import json
import secrets
import threading
import time
from datetime import timezone

import httpx
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select

from dashboard import i18n

from . import apple, auth, avisos, demo_mundo, google, gps_reglas, onboarding, push, salidas
from .deps import cuerpo, get_db
from .modelos import ActividadManual, Usuario, ahora

router = APIRouter()

MARCA_UA = "AhiLaLlevasApp/"
COOKIE_APP = "ahi_app"   # "android/<version>" or "ios/<version>": the Android WebView sends its default UA from the service worker
NONCE_SEGUNDOS = 600
MAX_NONCES = 5000
_candado = threading.Lock()
_nonces: dict[str, float] = {}   # nonce -> expira (monotónico); una sola instancia, así que la memoria basta


def es_app(request: Request) -> bool:
    """¿Pide la app nativa? (`ui.app`): by the UA marker or by the `ahi_app` cookie (the service worker's fetches carry the default UA)."""
    if MARCA_UA in request.headers.get("user-agent", ""):
        return True
    return request.cookies.get(COOKIE_APP, "").startswith(("android/", "ios/"))


def _nuevo_nonce() -> str:
    n, ahora = secrets.token_urlsafe(24), time.monotonic()
    with _candado:
        if len(_nonces) >= MAX_NONCES:
            for k in [k for k, v in _nonces.items() if v < ahora]:
                del _nonces[k]
            if len(_nonces) >= MAX_NONCES:
                _nonces.clear()
        _nonces[n] = ahora + NONCE_SEGUNDOS
    return n


def _gastar_nonce(n: str) -> bool:
    with _candado:
        vence = _nonces.pop(n, None)
    return vence is not None and vence >= time.monotonic()


def _json(request: Request) -> dict:
    try:
        d = json.loads(cuerpo(request) or b"{}")
    except ValueError:
        return {}
    return d if isinstance(d, dict) else {}


def _error(status: int = 400) -> JSONResponse:
    return JSONResponse({"error": "no"}, status_code=status)


def _permite(request: Request) -> bool:
    limite = request.app.state.__dict__.setdefault("limite_app_ip", auth.LimitePorIp(tope=60))
    return limite.permite(auth.ip_de(request))


def _sesion(db, u: Usuario) -> dict | JSONResponse:
    if u.suspendido is not None:   # the app shows its own «account suspended» message
        return JSONResponse({"error": "suspendida"}, status_code=403)
    return {"sesion": auth.crear_sesion(db, u), "nuevo": not onboarding.completo(db, u)}


@router.get("/api/app/nonce")
def nonce(request: Request):
    if not _permite(request):
        return _error(429)
    return {"nonce": _nuevo_nonce()}


@router.post("/api/app/codigo")
def codigo(request: Request, db=Depends(get_db)):
    d = _json(request)
    limite = request.app.state.__dict__.setdefault("limite_codigos_ip", auth.LimitePorIp())
    if limite.permite(auth.ip_de(request)):
        u = auth.crear_o_buscar(db, str(d.get("correo", "")))
        if u:
            idioma = d.get("idioma") if d.get("idioma") in i18n.idiomas() else (u.idioma or "es")
            cfg = request.app.state.settings
            c = auth.crear_codigo(db, cfg.secret_key, u)
            if c:
                request.app.state.enviar(cfg, auth.normalizar_correo(str(d.get("correo", ""))), i18n.t("correo.codigo_asunto", idioma), i18n.t("correo.codigo_texto", idioma, codigo=c))
    return {"ok": True}   # siempre lo mismo


@router.post("/api/app/entrar")
def entrar(request: Request, db=Depends(get_db)):
    if not _permite(request):
        return _error(429)
    d = _json(request)
    u = demo_mundo.gastar_codigo(db, request, str(d.get("correo", "")), str(d.get("codigo", "")))
    return _error() if u is None else _sesion(db, u)


@router.post("/api/app/google")
def entrar_google(request: Request, db=Depends(get_db)):
    if not _permite(request):
        return _error(429)
    d = _json(request)
    token, n = str(d.get("id_token", "")), str(d.get("nonce", ""))
    settings = request.app.state.settings
    if not token or not settings.google_client_id or not _gastar_nonce(n):
        return _error()
    try:
        claims = google.verificar_id_token(token, settings, google.jwks(request.app), n)
    except (google.GoogleError, httpx.HTTPError):
        return _error()
    sub, correo = str(claims["sub"]), auth.normalizar_correo(claims["email"])
    existente = db.scalar(select(Usuario).where(Usuario.google_sub == sub, Usuario.borrado.is_(None), Usuario.fusionada_en.is_(None)))
    u, _ = google.usuario_de_google(db, sub, correo, existente)
    return _error() if u is None else _sesion(db, u)


@router.post("/api/app/apple")
def entrar_apple(request: Request, db=Depends(get_db)):
    if not _permite(request):
        return _error(429)
    d = _json(request)
    token, n = str(d.get("identity_token", "")), str(d.get("nonce", ""))
    if not token or not _gastar_nonce(n):
        return _error()
    try:
        claims = apple.verify_identity_token(token, apple.jwks(request.app), n)
    except (apple.AppleError, httpx.HTTPError):
        return _error()
    u = apple.user_from_apple(db, claims)
    return _error() if u is None else _sesion(db, u)


# --- salidas con GPS (N4) ---

def _dueno(request: Request, db) -> Usuario | None:
    return auth.usuario_de_sesion(db, request.cookies.get(auth.COOKIE_SESION))


def _sin_sesion() -> JSONResponse:
    return JSONResponse({"error": "sesion"}, status_code=401)


@router.get("/api/app/gps")
def reglas_gps():
    """The numbers of the GPS rules: `{version, rules}`. Public (just numbers); the app asks at open and keeps them."""
    return JSONResponse(gps_reglas.cargar(), headers={"Cache-Control": "no-cache"})


@router.post("/api/app/salida")
def guardar_salida(request: Request, db=Depends(get_db)):
    u = _dueno(request, db)
    if u is None:
        return _sin_sesion()
    if not _permite(request):
        return _error(429)
    if int(request.headers.get("content-length") or 0) > salidas.MAX_BYTES:
        return _error(413)
    crudo = cuerpo(request)
    if len(crudo) > salidas.MAX_BYTES:
        return _error(413)
    try:
        d = json.loads(crudo or b"{}")
    except ValueError:
        return _error()
    if not isinstance(d, dict):
        return _error()
    ahora_utc = request.app.state.reloj().astimezone(timezone.utc).replace(tzinfo=None)
    try:
        v = salidas.validar(d, ahora_utc)
    except salidas.Invalida as e:
        return JSONResponse({"error": str(e)}, status_code=422)
    previa = salidas.de_salida(db, u.id, v["id"])
    if previa is not None:   # idempotente: lo mismo otra vez devuelve lo ya guardado
        return salidas.respuesta(db, previa)
    if db.scalar(select(ActividadManual.id).where(ActividadManual.salida_id == v["id"])) is not None:
        return _error(409)   # ese id ya es de otra persona
    try:
        fila = salidas.guardar(db, u.id, v)
    except salidas.Invalida as e:
        return JSONResponse({"error": str(e)}, status_code=422)
    if not fila.oculta and fila.distancia_m:
        avisos.avisar_actividad(db, request, u, [{"clave": f"m{fila.id}", "fecha": fila.fecha, "clase": fila.tipo, "km": fila.distancia_m / 1000}])
    return salidas.respuesta(db, fila)


@router.patch("/api/app/salida/{salida_id}")
def cambiar_salida(salida_id: str, request: Request, db=Depends(get_db)):
    u = _dueno(request, db)
    if u is None:
        return _sin_sesion()
    tipo = _json(request).get("tipo")
    if tipo not in salidas.TIPOS:
        return _error()
    fila = salidas.de_salida(db, u.id, salida_id)
    if fila is None:
        return _error(404)
    fila.tipo, fila.actualizada = tipo, ahora()
    db.commit()
    return salidas.respuesta(db, fila)


@router.delete("/api/app/salida/{salida_id}")
def borrar_salida(salida_id: str, request: Request, db=Depends(get_db)):
    u = _dueno(request, db)
    if u is None:
        return _sin_sesion()
    fila = salidas.de_salida(db, u.id, salida_id)
    if fila is None:
        return _error(404)
    salidas.borrar_ruta(db, fila.id)
    db.delete(fila)
    db.commit()
    return {"ok": True}


# --- push nativo (N3) ---

@router.post("/api/app/dispositivo")
def registrar_dispositivo(request: Request, db=Depends(get_db)):
    u = _dueno(request, db)
    if u is None:
        return _sin_sesion()
    d = _json(request)
    token, plataforma = d.get("token_apns") or d.get("token_fcm"), d.get("plataforma")
    if plataforma == "ios" and d.get("entorno") == "sandbox":
        plataforma = "ios-dev"   # iOS debug builds get sandbox APNs tokens (docs/CONTRATO_APP.md)
    if not isinstance(token, str) or not 20 <= len(token) <= 500 or plataforma not in push.PLATAFORMAS:
        return _error()
    push.registrar_dispositivo(db, u.id, auth.hash_token(request.cookies.get(auth.COOKIE_SESION)), token, plataforma)
    return {"ok": True}


@router.delete("/api/app/dispositivo")
def quitar_dispositivo(request: Request, db=Depends(get_db)):
    u = _dueno(request, db)
    if u is None:
        return _sin_sesion()
    d = _json(request)
    token = d.get("token_apns") or d.get("token_fcm")
    if not isinstance(token, str) or not token:
        return _error()
    push.quitar_dispositivo(db, u.id, token)
    return {"ok": True}
