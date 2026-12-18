"""Login para las apps nativas (Android/iOS): JSON, sin CSRF ni cookies. Devuelven el mismo valor de sesión que la cookie.
Contrato: docs/REQUISITOS_NATIVA.md §8."""
import json
import secrets
import threading
import time

import httpx
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select

from dashboard import i18n

from . import auth, google, onboarding
from .deps import cuerpo, get_db
from .modelos import Usuario

router = APIRouter()

MARCA_UA = "AhiLaLlevasApp/"
NONCE_SEGUNDOS = 600
MAX_NONCES = 5000
_candado = threading.Lock()
_nonces: dict[str, float] = {}   # nonce -> expira (monotónico); una sola instancia, así que la memoria basta


def es_app(request: Request) -> bool:
    """¿Pide la app nativa? (`ui.app`)"""
    return MARCA_UA in request.headers.get("user-agent", "")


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


def _sesion(db, u: Usuario) -> dict:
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
                request.app.state.enviar(cfg, u.correo, i18n.t("correo.codigo_asunto", idioma), i18n.t("correo.codigo_texto", idioma, codigo=c))
    return {"ok": True}   # siempre lo mismo


@router.post("/api/app/entrar")
def entrar(request: Request, db=Depends(get_db)):
    if not _permite(request):
        return _error(429)
    d = _json(request)
    u = auth.gastar_codigo(db, request.app.state.settings.secret_key, str(d.get("correo", "")), str(d.get("codigo", "")))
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
    existente = db.scalar(select(Usuario).where(Usuario.google_sub == sub, Usuario.borrado.is_(None)))
    u, _ = google.usuario_de_google(db, sub, correo, existente)
    return _error() if u is None else _sesion(db, u)
