"""Signed-in uploads (`/api/app/actividades`, `/api/app/sueno`, `/api/app/salida`) are limited per account, not per IP: many people behind one
IP (a family, a gym, a campus) do not lock each other out. The sign-in endpoints keep the IP limit."""
import json

from ayudas import listo
from web import auth


def subir(cl, url="/api/app/actividades"):
    return cl.post(url, content=json.dumps({"basura": 1})).status_code   # 422/400 = it passed the rate limit; 429 = limited


def dos_cuentas(ctx):
    _, a = listo(ctx, "a@x.com")
    _, b = listo(ctx, "b@x.com")
    return a, b


def test_el_limite_por_ip_ya_no_frena_a_quien_ya_inicio_sesion(web_ctx):
    a, b = dos_cuentas(web_ctx)
    web_ctx.app.state.__dict__["limite_app_ip"] = auth.LimitePorIp(tope=1)   # the old shared bucket: would block the second person
    assert 429 not in [subir(a), subir(b), subir(a), subir(b)]


def test_cada_cuenta_tiene_su_propio_tope(web_ctx):
    a, b = dos_cuentas(web_ctx)
    web_ctx.app.state.__dict__["limite_app_cuenta"] = auth.LimitePorIp(tope=2)
    assert [subir(a), subir(a), subir(a)][-1] == 429
    assert subir(b) != 429                       # another account behind the same IP is unaffected
    assert subir(a, "/api/app/sueno") == 429     # the bucket is per account across the upload endpoints
    assert subir(a, "/api/app/salida") == 429


def test_el_inicio_de_sesion_sigue_limitado_por_ip(web_ctx):
    cl = web_ctx.cliente()
    web_ctx.app.state.__dict__["limite_app_ip"] = auth.LimitePorIp(tope=2)
    assert [cl.get("/api/app/nonce").status_code for _ in range(3)] == [200, 200, 429]
