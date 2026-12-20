"""iOS push straight to APNs (web/push.py): provider JWT, payload, host per environment, disabled when unset, dead tokens."""
import json

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

from ayudas import listo
from web import push
from web.config import Settings
from test_web_app_push import con_sesion, dispositivos, mandar

TOKEN = "ab12" * 16   # 64 hex characters, like a real APNs token


@pytest.fixture(scope="module")
def llave():
    k = ec.generate_private_key(ec.SECP256R1())
    pem = k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
    return pem, k.public_key()


def activar(ctx, pem):
    ctx.settings.apns_key, ctx.settings.apns_key_id, ctx.settings.apns_team_id = pem, "KEYID12345", "TEAMID1234"


def reg(cl, token=TOKEN, entorno="production"):
    return cl.post("/api/app/dispositivo", content=json.dumps({"token_apns": token, "plataforma": "ios", "entorno": entorno}))


def test_jwt_headers_claims_and_cache(llave):
    pem, pub = llave
    s = Settings(apns_key=pem, apns_key_id="KEYID12345", apns_team_id="TEAMID1234")
    token = push.jwt_apns(s, ahora_ts=1_000_000)
    h = jwt.get_unverified_header(token)
    assert h["alg"] == "ES256" and h["kid"] == "KEYID12345"
    claims = jwt.decode(token, pub, algorithms=["ES256"], options={"verify_iat": False})
    assert claims == {"iss": "TEAMID1234", "iat": 1_000_000}
    assert push.jwt_apns(s, ahora_ts=1_000_000 + 49 * 60) == token          # cached
    assert push.jwt_apns(s, ahora_ts=1_000_000 + 51 * 60) != token          # renewed after ~50 min


def test_register_environment_selects_platform(web_ctx):
    uid, cl = listo(web_ctx)
    assert reg(cl, entorno="sandbox").status_code == 200
    assert dispositivos(web_ctx) == [(uid, TOKEN, "ios-dev")]
    assert reg(cl).status_code == 200
    assert dispositivos(web_ctx) == [(uid, TOKEN, "ios")]
    assert cl.request("DELETE", "/api/app/dispositivo", content=json.dumps({"token_apns": TOKEN})).status_code == 200
    assert dispositivos(web_ctx) == []


@pytest.mark.parametrize("entorno,host", [("production", "https://api.push.apple.com"), ("sandbox", "https://api.sandbox.push.apple.com")])
def test_payload_and_host(web_ctx, llave, entorno, host):
    activar(web_ctx, llave[0])
    uid, cl = listo(web_ctx)
    con_sesion(web_ctx, uid, cl)
    reg(cl, entorno=entorno)
    assert mandar(web_ctx, uid, urgente=True) == 1
    e = web_ctx.push_enviados[0]
    assert e.apns and e.endpoint == f"{host}/3/device/{TOKEN}"
    assert e.cabeceras["apns-topic"] == "com.ahilallevas.app" and e.cabeceras["apns-push-type"] == "alert"
    assert e.cabeceras["apns-priority"] == "10" and e.cabeceras["apns-collapse-id"] == "tag-1"
    assert e.cabeceras["authorization"].startswith("bearer ")
    assert json.loads(e.cuerpo) == {"aps": {"alert": {"title": "Título", "body": "Cuerpo"}, "sound": "default", "thread-id": "tag-1"},
                                    "url": "/#x", "tipo": "social", "tag": "tag-1"}


def test_disabled_when_any_setting_is_empty(web_ctx, llave):
    activar(web_ctx, llave[0])
    web_ctx.settings.apns_team_id = ""
    uid, cl = listo(web_ctx)
    con_sesion(web_ctx, uid, cl)
    reg(cl)
    assert mandar(web_ctx, uid) == 0 and web_ctx.push_enviados == []


def test_non_hex_token_is_skipped(web_ctx, llave):
    activar(web_ctx, llave[0])
    uid, cl = listo(web_ctx)
    con_sesion(web_ctx, uid, cl)
    reg(cl, token="../x" * 10)
    assert mandar(web_ctx, uid) == 0 and web_ctx.push_enviados == []


def test_dead_token_deletes_the_row(web_ctx, llave):
    activar(web_ctx, llave[0])
    uid, cl = listo(web_ctx)
    con_sesion(web_ctx, uid, cl)
    reg(cl)
    web_ctx.push_codigos.append(404)   # what `_uno_apns` returns for a dead token
    assert mandar(web_ctx, uid) == 0
    assert dispositivos(web_ctx) == []


@pytest.mark.parametrize("status,body,esperado", [
    (410, "{}", 404), (400, '{"reason":"BadDeviceToken"}', 404), (400, '{"reason":"Unregistered"}', 404),
    (400, '{"reason":"PayloadEmpty"}', 400), (403, '{"reason":"ExpiredProviderToken"}', 401), (200, "", 200),
])
def test_apns_response_mapping(status, body, esperado):
    class R:
        status_code = status
        text = body

        def json(self):
            return json.loads(self.text)

    class C:
        def post(self, *a, **k):
            return R()

    assert push._uno_apns(C(), push.Envio("https://x/3/device/a", {}, b"{}", apns=True)) == esperado
