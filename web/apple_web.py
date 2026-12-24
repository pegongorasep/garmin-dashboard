"""Sign in with Apple on the web (mirrors google.py). Apple answers with a cross-site `form_post`, so:
- the state cookie is `SameSite=None; Secure` on `/entrar/apple` only (a Lax cookie would not travel on that POST);
- the POST (`vuelta`) is exempt from the CSRF form check: it is authenticated by state cookie + nonce + Apple's signature, and it
  does nothing but verify and store a one-use, 2-minute ticket, then redirect (303) to a same-site GET (`fin`);
- `fin` has the Lax session cookie, so it can see who is signed in (link/merge) and does all the account logic."""
import base64
import json
import secrets
from datetime import timedelta
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select

from . import apple, auth, fusion, oauth, onboarding, registro_nuevo
from .deps import actual, campos, get_db, idioma_de_pagina, pagina_suspendida, poner_sesion, render, settings as get_settings
from .modelos import BoletoApple, Usuario, ahora

AUTHORIZE = "https://appleid.apple.com/auth/authorize"
COOKIE = "apple_estado"
PATH = "/entrar/apple"
SECONDS = 600
TICKET_MINUTES = 2

router = APIRouter()


def _reject(request, key="apple.sesion", status=400):
    resp = render(request, "mensaje.html", status=status, titulo=request.state.t("apple.no_entrar"), texto=request.state.t(key))
    resp.delete_cookie(COOKIE, path=PATH)
    return resp


def _read_cookie(request) -> dict | None:
    raw = request.cookies.get(COOKIE, "")
    try:
        c = json.loads(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)))
        return c if isinstance(c, dict) and c.get("s") and c.get("n") else None
    except Exception:
        return None


@router.get("/entrar/apple")
def start(ligar: str = "", usuario=Depends(actual), settings=Depends(get_settings)):
    if not settings.apple_services_id:
        return RedirectResponse("/entrar", 303)
    if ligar and usuario is None:
        return RedirectResponse("/entrar", 303)
    state, nonce = secrets.token_urlsafe(24), secrets.token_urlsafe(24)
    url = AUTHORIZE + "?" + urlencode({
        "client_id": settings.apple_services_id, "redirect_uri": f"{settings.base_url}/entrar/apple/vuelta",
        "response_type": "code id_token", "response_mode": "form_post", "scope": "name email",
        "state": state, "nonce": apple.hashed_nonce(nonce)})   # Apple copies the nonce into the token as sent: we send the hash
    resp = RedirectResponse(url, 303)
    value = base64.urlsafe_b64encode(json.dumps({"s": state, "n": nonce, "l": bool(ligar)}).encode()).rstrip(b"=").decode()
    resp.set_cookie(COOKIE, value, max_age=SECONDS, httponly=True, secure=True, samesite="none", path=PATH)
    return resp


@router.post("/entrar/apple/vuelta")
def callback(request: Request, form=Depends(campos), db=Depends(get_db), settings=Depends(get_settings)):
    """Apple's form_post (cross-site, no CSRF token by design). Verifies and parks the claims in a one-use ticket."""
    c = _read_cookie(request)
    state = str(form.get("state") or "")
    if not c or not state or not secrets.compare_digest(str(c["s"]), state) or form.get("error") or not form.get("id_token"):
        return _reject(request)
    if not settings.apple_services_id:
        return _reject(request, "apple.verificar")
    try:
        claims = apple.verify_identity_token(str(form["id_token"]), apple.jwks(request.app), c["n"], audience=settings.apple_services_id)
        # (Apple's `nonce` in the token is the hash we sent; verify_identity_token compares it with hashed_nonce(raw).)
    except (apple.AppleError, httpx.HTTPError, KeyError):
        return _reject(request, "apple.verificar")
    ticket = secrets.token_urlsafe(32)
    db.add(BoletoApple(token_hash=auth.hash_token(ticket), estado_hash=auth.hash_token(state), ligar=bool(c.get("l")),
                       claims={"sub": str(claims["sub"]), "email": str(claims.get("email", "")),
                               "email_verified": claims.get("email_verified") in (True, "true")},
                       expira=ahora() + timedelta(minutes=TICKET_MINUTES)))
    db.commit()
    return RedirectResponse("/entrar/apple/fin?" + urlencode({"t": ticket}), 303)


@router.get("/entrar/apple/fin")
def finish(request: Request, t: str = "", usuario=Depends(actual), db=Depends(get_db), settings=Depends(get_settings)):
    c = _read_cookie(request)
    if not c or not t:
        return _reject(request)
    row = db.scalar(select(BoletoApple).where(BoletoApple.token_hash == auth.hash_token(t)).with_for_update())
    if (row is None or row.usada_en is not None or row.expira <= ahora()
            or not secrets.compare_digest(row.estado_hash, auth.hash_token(str(c["s"])))):
        return _reject(request)
    row.usada_en = ahora()
    db.commit()
    claims = row.claims
    sub = claims["sub"]

    if row.ligar:
        if usuario is None:
            return RedirectResponse("/entrar", 303)
        other = db.scalar(select(Usuario).where(Usuario.apple_sub == sub, Usuario.borrado.is_(None), Usuario.fusionada_en.is_(None)))
        if other is not None and other.id != usuario.id:   # the Apple of ANOTHER account: proof for the merge page
            cookie = request.cookies.get(auth.COOKIE_SESION)
            p = fusion.crear_prueba_sub(db, usuario, "apple", sub, auth.hash_token(cookie) if cookie else None)
            resp = RedirectResponse(f"/cuenta/unir/{p.id}", 303)
        elif usuario.apple_sub and usuario.apple_sub != sub:   # this account already has a different Apple
            resp = RedirectResponse("/cuenta/formas?m=no_se_pudo", 303)
        else:
            if usuario.apple_sub != sub:
                usuario.apple_sub = sub
                db.commit()
            resp = RedirectResponse("/cuenta/formas?m=apple_ligada", 303)
        resp.delete_cookie(COOKIE, path=PATH)
        return resp

    email = auth.normalizar_correo(str(claims.get("email", "")))
    u = apple.user_from_apple(db, claims, create=not registro_nuevo.preguntar(email))
    if u == apple.WOULD_CREATE:   # would create an account: ask «¿Es tu primera vez?» first (unless this IS the «Ya tengo cuenta» flow)
        if registro_nuevo.en_curso(request, db) is not None:
            return _reject(request, "nuevo.no_encontrada")
        resp = registro_nuevo.parar(request, db, "apple", email, sub, None)
        resp.delete_cookie(COOKIE, path=PATH)
        return resp
    if u is None:
        return _reject(request, "apple.cuenta_otra")
    if u.suspendido is not None:
        return pagina_suspendida(request)
    normal = oauth.destino_login(request.cookies.get(oauth.COOKIE_VOLVER, ""), onboarding.completo(db, u))
    resp = registro_nuevo.vincular(db, request, u, normal) or RedirectResponse(normal, 303)
    poner_sesion(resp, auth.crear_sesion(db, u, idioma_de_pagina(request)), settings)
    resp.delete_cookie(oauth.COOKIE_VOLVER, path="/")
    resp.delete_cookie(COOKIE, path=PATH)
    return resp
