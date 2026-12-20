"""Sign in with Apple (native iOS app and, via `apple_web.py`, the web): verifies the identity token and finds or creates the account.
No routes here (the route is `POST /api/app/apple` in `app_nativa.py`)."""
import hashlib
import secrets
import time

import httpx
import jwt
from sqlalchemy import select

from . import auth
from .modelos import Usuario

KEYS_URL = "https://appleid.apple.com/auth/keys"
ISSUER = "https://appleid.apple.com"
AUDIENCE = "com.ahilallevas.app"   # the app's bundle id: Apple puts it in `aud` for native sign-in
JWKS_SECONDS = 3600


class AppleError(Exception):
    pass


def jwks_http() -> dict:
    r = httpx.get(KEYS_URL, timeout=10)
    r.raise_for_status()
    return r.json()


def jwks(app) -> dict:
    """Apple's public keys, cached for an hour (tests replace the fetch with `app.state.apple_jwks`)."""
    cache = app.state.__dict__.setdefault("apple_jwks_cache", {"t": 0.0, "data": None})
    if cache["data"] is None or time.time() - cache["t"] > JWKS_SECONDS:
        fetch = getattr(app.state, "apple_jwks", None) or jwks_http
        cache["data"], cache["t"] = fetch(), time.time()
    return cache["data"]


def hashed_nonce(raw: str) -> str:
    """What the app sends to Apple (`request.nonce`) and Apple copies into the token: SHA-256 of the raw nonce, hex."""
    return hashlib.sha256(raw.encode()).hexdigest()


def verify_identity_token(token: str, keys: dict, raw_nonce: str, audience: str = AUDIENCE) -> dict:
    """Claims of the identity token, or AppleError (signature, iss, aud, exp, nonce, sub). `audience` is the app's bundle id
    (native) or the web Services ID."""
    try:
        kid = jwt.get_unverified_header(token).get("kid")
        found = [k for k in jwt.PyJWKSet.from_dict(keys).keys if k.key_id == kid]
        if not found:
            raise AppleError("unknown key")
        c = jwt.decode(token, found[0].key, algorithms=["RS256"], audience=audience, issuer=ISSUER,
                       options={"require": ["exp", "iss", "aud", "sub"]})
    except jwt.PyJWTError as e:
        raise AppleError(str(e))
    if not secrets.compare_digest(str(c.get("nonce", "")), hashed_nonce(raw_nonce)):
        raise AppleError("nonce")
    return c


WOULD_CREATE = "would_create"   # returned by `user_from_apple(create=False)` when the sign-in would create an account


def user_from_apple(db, claims: dict, create: bool = True) -> Usuario | None | str:
    """The account of this Apple identity: by `sub`, else by the verified email (linking it), else a new one
    (open sign-up). None when it cannot be done (no usable email for a new person, or the email belongs to an account
    already linked to another Apple identity). The email may be a private-relay address; that is fine.
    With `create=False` it never creates: it returns WOULD_CREATE instead (the caller asks «¿Es tu primera vez?», web/registro_nuevo.py)."""
    sub = str(claims["sub"])
    existing = db.scalar(select(Usuario).where(Usuario.apple_sub == sub, Usuario.borrado.is_(None), Usuario.fusionada_en.is_(None)))
    if existing is not None:
        return existing
    verified = claims.get("email_verified") in (True, "true")
    email = auth.normalizar_correo(str(claims.get("email", ""))) if verified else ""
    if not email:
        return None
    u = auth.buscar_por_correo(db, email)
    if u is not None and u.apple_sub:
        return None
    if u is None and not create:
        return WOULD_CREATE
    if u is None:
        u = auth.crear_o_buscar(db, email)
        if u is None:
            return None
    u.apple_sub = sub
    db.commit()
    return u

