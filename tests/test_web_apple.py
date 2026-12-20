"""POST /api/app/apple: Sign in with Apple identity token (throwaway RSA key, mocked Apple JWKS)."""
import hashlib
import json
import time

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from tests.ayudas import crear_usuario
from web import apple, auth

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
JWK = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(KEY.public_key()))
JWK.update(kid="a1", alg="RS256", use="sig")


def sign(raw_nonce, key=KEY, **claims):
    base = {"iss": apple.ISSUER, "aud": apple.AUDIENCE, "exp": int(time.time()) + 300, "sub": "001.apple.sub",
            "email": "a@privaterelay.appleid.com", "email_verified": "true",
            "nonce": hashlib.sha256(raw_nonce.encode()).hexdigest()}
    base.update(claims)
    base = {k: v for k, v in base.items() if v is not None}
    return jwt.encode(base, key, algorithm="RS256", headers={"kid": "a1"})


def post(ctx, cl, token, nonce):
    ctx.app.state.apple_jwks = lambda: {"keys": [JWK]}
    return cl.post("/api/app/apple", content=json.dumps({"identity_token": token, "nonce": nonce}))


def fresh(cl):
    return cl.get("/api/app/nonce").json()["nonce"]


def test_creates_the_account_and_stores_the_sub(web_ctx):
    cl = web_ctx.cliente()
    n = fresh(cl)
    r = post(web_ctx, cl, sign(n), n)
    assert r.status_code == 200 and r.json()["nuevo"] is True and r.json()["sesion"]
    with web_ctx.sesiones() as db:
        assert auth.buscar_por_correo(db, "a@privaterelay.appleid.com").apple_sub == "001.apple.sub"


def test_second_sign_in_finds_the_account_by_sub_even_without_email(web_ctx):
    cl = web_ctx.cliente()
    n = fresh(cl)
    post(web_ctx, cl, sign(n), n)
    n2 = fresh(cl)
    r = post(web_ctx, cl, sign(n2, email=None, email_verified=None), n2)
    assert r.status_code == 200
    with web_ctx.sesiones() as db:
        assert db.query(auth.Usuario).count() == 1


def test_links_an_existing_account_by_verified_email(web_ctx):
    crear_usuario(web_ctx, "ya@x.com")
    cl = web_ctx.cliente()
    n = fresh(cl)
    assert post(web_ctx, cl, sign(n, email="ya@x.com", email_verified=True), n).status_code == 200
    with web_ctx.sesiones() as db:
        assert auth.buscar_por_correo(db, "ya@x.com").apple_sub == "001.apple.sub"


def test_rejections(web_ctx):
    cl = web_ctx.cliente()
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    cases = [
        lambda n: sign(n, key=other),                      # wrong signature
        lambda n: sign(n, iss="https://evil.example"),
        lambda n: sign(n, aud="com.other.app"),
        lambda n: sign(n, exp=int(time.time()) - 10),      # expired
        lambda n: sign(n, nonce="not-the-hash"),           # nonce claim is not sha256(raw)
        lambda n: sign(n, email_verified="false"),         # new person with unverified email
        lambda n: sign(n, email=None, email_verified=None),  # new person, no email, unknown sub
    ]
    for make in cases:
        n = fresh(cl)
        assert post(web_ctx, cl, make(n), n).status_code == 400
    n = fresh(cl)
    assert post(web_ctx, cl, sign(n), "never-issued").status_code == 400   # nonce we did not give
    assert post(web_ctx, cl, "garbage", fresh(cl)).status_code == 400


def test_nonce_is_single_use(web_ctx):
    cl = web_ctx.cliente()
    n = fresh(cl)
    assert post(web_ctx, cl, sign(n), n).status_code == 200
    assert post(web_ctx, cl, sign(n), n).status_code == 400


def test_email_of_an_account_linked_to_another_apple_identity_is_refused(web_ctx):
    cl = web_ctx.cliente()
    n = fresh(cl)
    post(web_ctx, cl, sign(n), n)
    n2 = fresh(cl)
    assert post(web_ctx, cl, sign(n2, sub="other.sub"), n2).status_code == 400


def test_rate_limit_and_account_deletion(web_ctx):
    cl = web_ctx.cliente()
    n = fresh(cl)
    post(web_ctx, cl, sign(n), n)
    with web_ctx.sesiones() as db:
        from web import cuenta
        u = auth.buscar_por_correo(db, "a@privaterelay.appleid.com")
        assert cuenta.datos_de(db, u)["cuenta.json"]["apple_ligada"] is True
        cuenta.borrar_cuenta(db, u)
        assert auth.buscar_por_correo(db, "a@privaterelay.appleid.com") is None
    web_ctx.app.state.__dict__["limite_app_ip"] = auth.LimitePorIp(tope=1)
    cl.get("/api/app/nonce")
    assert post(web_ctx, cl, "x", "y").status_code == 429
