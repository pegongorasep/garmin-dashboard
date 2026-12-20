"""Sign in with Apple on the web: form_post callback, one-use ticket, link and merge proof (throwaway RSA key, mocked JWKS)."""
import json
import time
from urllib.parse import parse_qs, urlsplit

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from tests.ayudas import crear_usuario, csrf_de
from tests.test_web_cuentas import entrar
from web import apple, apple_web, auth
from web.modelos import BoletoApple, Usuario, ahora

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
JWK = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(KEY.public_key()))
JWK.update(kid="w1", alg="RS256", use="sig")
SERVICES = "com.ahilallevas.web"


def setup(ctx):
    ctx.settings.apple_services_id = SERVICES
    ctx.app.state.apple_jwks = lambda: {"keys": [JWK]}


def start(ctx, cl, **q):
    r = cl.get("/entrar/apple", params=q)
    assert r.status_code == 303
    p = parse_qs(urlsplit(r.headers["location"]).query)
    assert urlsplit(r.headers["location"]).netloc == "appleid.apple.com"
    assert p["response_mode"] == ["form_post"] and p["response_type"] == ["code id_token"] and p["scope"] == ["name email"]
    assert p["client_id"] == [SERVICES]
    sc = [h for h in r.headers.get_list("set-cookie") if h.startswith("apple_estado=")][0].lower()
    assert "samesite=none" in sc and "secure" in sc and "httponly" in sc and "path=/entrar/apple" in sc
    return p["state"][0], p["nonce"][0]   # nonce = the hash Apple copies into the token


def token(nonce, aud=SERVICES, key=KEY, **claims):
    base = {"iss": apple.ISSUER, "aud": aud, "exp": int(time.time()) + 300, "sub": "web.sub.1",
            "email": "nuevo@x.com", "email_verified": "true", "nonce": nonce}
    base.update(claims)
    return jwt.encode({k: v for k, v in base.items() if v is not None}, key, algorithm="RS256", headers={"kid": "w1"})


def post(cl, state, tok, **extra):
    return cl.post("/entrar/apple/vuelta", data={"state": state, "id_token": tok, "code": "c", **extra})


def flow(ctx, cl, **q):
    setup(ctx)
    state, nonce = start(ctx, cl, **q)
    r = post(cl, state, token(nonce))
    assert r.status_code == 303 and r.headers["location"].startswith("/entrar/apple/fin?t=")
    return r.headers["location"]


def test_full_sign_in_creates_account_and_session(web_ctx):
    cl = web_ctx.cliente()
    r = cl.get(flow(web_ctx, cl))   # a new identity: the question first (tests/test_web_cuenta_nueva.py), nothing created yet
    assert r.status_code == 303 and r.headers["location"].startswith("/cuenta/nueva/")
    with web_ctx.sesiones() as db:
        assert db.query(Usuario).filter_by(apple_sub="web.sub.1").count() == 0
    r = cl.post(r.headers["location"] + "/crear", data={"csrf": csrf_de(cl.get(r.headers["location"]).text)})
    assert r.status_code == 303 and auth.COOKIE_SESION in r.headers.get("set-cookie", "")
    with web_ctx.sesiones() as db:
        u = db.query(Usuario).filter_by(apple_sub="web.sub.1").one()
        assert u.correo == "nuevo@x.com"


def test_same_sub_as_ios_app_lands_on_same_account(web_ctx):
    uid = crear_usuario(web_ctx, "viejo@x.com")
    with web_ctx.sesiones() as db:
        db.get(Usuario, uid).apple_sub = "web.sub.1"
        db.commit()
    cl = web_ctx.cliente()
    cl.get(flow(web_ctx, cl))
    with web_ctx.sesiones() as db:
        assert db.query(Usuario).filter_by(apple_sub="web.sub.1").count() == 1


def test_link_free_sub(web_ctx):
    uid = crear_usuario(web_ctx, "yo@x.com")
    cl = web_ctx.cliente()
    cl = entrar(web_ctx, cl, "yo@x.com")
    r = cl.get(flow(web_ctx, cl, ligar=1))
    assert r.headers["location"] == "/cuenta/formas?m=apple_ligada"
    with web_ctx.sesiones() as db:
        assert db.get(Usuario, uid).apple_sub == "web.sub.1"


def test_link_taken_sub_goes_to_merge_proof(web_ctx):
    crear_usuario(web_ctx, "yo@x.com")
    otro = crear_usuario(web_ctx, "otro@x.com")
    with web_ctx.sesiones() as db:
        db.get(Usuario, otro).apple_sub = "web.sub.1"
        db.commit()
    cl = web_ctx.cliente()
    cl = entrar(web_ctx, cl, "yo@x.com")
    r = cl.get(flow(web_ctx, cl, ligar=1))
    assert r.headers["location"].startswith("/cuenta/unir/")


def test_link_without_session_goes_to_entrar(web_ctx):
    setup(web_ctx)
    assert web_ctx.cliente().get("/entrar/apple?ligar=1").headers["location"] == "/entrar"


def test_ticket_is_one_use_and_bound_to_state(web_ctx):
    cl = web_ctx.cliente()
    loc = flow(web_ctx, cl)
    assert cl.get(loc).status_code == 303
    assert cl.get(loc).status_code == 400   # reused
    # another browser (no state cookie) cannot use a ticket
    cl2 = web_ctx.cliente()
    loc2 = flow(web_ctx, cl)
    assert cl2.get(loc2).status_code == 400


def test_expired_and_missing_ticket(web_ctx):
    cl = web_ctx.cliente()
    loc = flow(web_ctx, cl)
    with web_ctx.sesiones() as db:
        for b in db.query(BoletoApple):
            b.expira = ahora().replace(year=2000)
        db.commit()
    assert cl.get(loc).status_code == 400
    assert cl.get("/entrar/apple/fin").status_code == 400
    assert cl.get("/entrar/apple/fin?t=nope").status_code == 400


def test_wrong_state_error_and_nonce_rejected(web_ctx):
    setup(web_ctx)
    cl = web_ctx.cliente()
    state, nonce = start(web_ctx, cl)
    assert post(cl, "otro", token(nonce)).status_code == 400
    assert post(cl, state, token(nonce), error="user_cancelled_authorize").status_code == 400
    assert post(cl, state, token("no-es-el-hash")).status_code == 400
    assert post(cl, state, token(nonce, key=rsa.generate_private_key(public_exponent=65537, key_size=2048))).status_code == 400
    assert post(web_ctx.cliente(), state, token(nonce)).status_code == 400   # no cookie
    with web_ctx.sesiones() as db:
        assert db.query(BoletoApple).count() == 0


def test_audience_is_separate_for_web_and_native(web_ctx):
    setup(web_ctx)
    cl = web_ctx.cliente()
    state, nonce = start(web_ctx, cl)
    assert post(cl, state, token(nonce, aud=apple.AUDIENCE)).status_code == 400   # bundle id token on the web
    raw = "r" * 20
    t = token(apple.hashed_nonce(raw), aud=SERVICES)
    try:
        apple.verify_identity_token(t, {"keys": [JWK]}, raw)   # Services ID token for the native audience
        assert False
    except apple.AppleError:
        pass
    assert apple.verify_identity_token(t, {"keys": [JWK]}, raw, audience=SERVICES)["sub"] == "web.sub.1"


def test_buttons_hidden_without_setting(web_ctx):
    cl = web_ctx.cliente()
    assert "/entrar/apple" not in cl.get("/entrar").text
    assert cl.get("/entrar/apple").headers["location"] == "/entrar"
    assert post(cl, "x", "y").status_code == 400
    web_ctx.settings.apple_services_id = SERVICES
    assert "/entrar/apple" in cl.get("/entrar").text
    crear_usuario(web_ctx, "yo@x.com")
    cl = entrar(web_ctx, cl, "yo@x.com")
    assert "/entrar/apple?ligar=1" in cl.get("/cuenta/formas").text


def test_only_the_callback_skips_csrf(web_ctx):
    import inspect
    cl = web_ctx.cliente()
    assert cl.post("/entrar", data={"correo": "a@x.com"}).status_code == 403   # normal forms still need the CSRF token
    assert cl.post("/entrar/apple/vuelta", data={}).status_code == 400   # the callback is judged by state/nonce/signature instead
    src = inspect.getsource(apple_web)
    assert src.count("Depends(campos)") == 1 and "Depends(formulario)" not in src   # the single exemption: the POST callback
