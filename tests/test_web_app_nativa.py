from tests.ayudas import codigo_de, crear_usuario
from tests.test_web_google import JWK, LLAVE, activar  # noqa: F401
import jwt
import time

from web import app_nativa, auth

UA = {"user-agent": "Mozilla/5.0 AhiLaLlevasApp/1.0 (android)"}


def pedir_codigo(ctx, cl, correo="nueva@x.com"):
    r = cl.post("/api/app/codigo", content=f'{{"correo": "{correo}", "idioma": "es"}}')
    assert r.status_code == 200
    return codigo_de(ctx)


def test_codigo_entrar_y_la_sesion_sirve_como_cookie(web_ctx):
    cl = web_ctx.cliente()
    c = pedir_codigo(web_ctx, cl)
    mal = cl.post("/api/app/entrar", content='{"correo": "nueva@x.com", "codigo": "000000"}')
    assert mal.status_code == 400
    r = cl.post("/api/app/entrar", content=f'{{"correo": "nueva@x.com", "codigo": "{c}"}}')
    assert r.status_code == 200 and r.json()["nuevo"] is True
    otro = web_ctx.cliente()
    otro.cookies.set(auth.COOKIE_SESION, r.json()["sesion"])
    assert otro.get("/entrar").headers["location"] == "/"   # con sesión, /entrar la reconoce
    assert cl.post("/api/app/entrar", content=f'{{"correo": "nueva@x.com", "codigo": "{c}"}}').status_code == 400   # un solo uso


def test_correo_invalido_responde_200_sin_correo(web_ctx):
    n = len(web_ctx.enviados)
    assert web_ctx.cliente().post("/api/app/codigo", content='{"correo": "mal"}').status_code == 200
    assert len(web_ctx.enviados) == n


def firmar(**claims):
    base = {"iss": "https://accounts.google.com", "aud": "cid", "exp": int(time.time()) + 300,
            "sub": "sub-9", "email": "g@x.com", "email_verified": True}
    base.update(claims)
    return jwt.encode(base, LLAVE, algorithm="RS256", headers={"kid": "k1"})


def test_google_nonce_de_un_solo_uso(web_ctx):
    activar(web_ctx)
    cl = web_ctx.cliente()
    n = cl.get("/api/app/nonce").json()["nonce"]
    cuerpo = lambda t, nn: f'{{"id_token": "{t}", "nonce": "{nn}"}}'  # noqa: E731
    r = cl.post("/api/app/google", content=cuerpo(firmar(nonce=n), n))
    assert r.status_code == 200 and r.json()["nuevo"] is True
    with web_ctx.sesiones() as db:
        assert auth.buscar_por_correo(db, "g@x.com").google_sub == "sub-9"
    assert cl.post("/api/app/google", content=cuerpo(firmar(nonce=n), n)).status_code == 400   # nonce gastado
    n2 = cl.get("/api/app/nonce").json()["nonce"]
    assert cl.post("/api/app/google", content=cuerpo(firmar(nonce="otro"), n2)).status_code == 400   # nonce del token distinto
    n3 = cl.get("/api/app/nonce").json()["nonce"]
    assert cl.post("/api/app/google", content=cuerpo(firmar(nonce=n3, aud="x"), n3)).status_code == 400
    assert cl.post("/api/app/google", content=cuerpo(firmar(nonce="inventado"), "inventado")).status_code == 400   # nonce que no dimos


def test_limite_por_ip(web_ctx):
    cl = web_ctx.cliente()
    web_ctx.app.state.__dict__["limite_app_ip"] = auth.LimitePorIp(tope=2)
    assert [cl.get("/api/app/nonce").status_code for _ in range(3)] == [200, 200, 429]
    web_ctx.app.state.__dict__["limite_codigos_ip"] = auth.LimitePorIp(tope=1)
    n = len(web_ctx.enviados)
    cl.post("/api/app/codigo", content='{"correo": "a@x.com"}')
    cl.post("/api/app/codigo", content='{"correo": "b@x.com"}')
    assert len(web_ctx.enviados) == n + 1


def test_ui_app_solo_con_el_user_agent(web_ctx):
    from tests.ayudas import entrar
    crear_usuario(web_ctx, "a@x.com", con_ajustes=True)
    cl = entrar(web_ctx, web_ctx.cliente(), "a@x.com")
    sin = cl.get("/data.json")
    assert sin.status_code == 200 and "app" not in sin.json()["ui"]
    con = cl.get("/data.json", headers=UA)
    assert con.json()["ui"]["app"] is True
    assert "app" not in cl.get("/data.json").json()["ui"]   # la caché no los mezcla
    assert app_nativa.MARCA_UA in UA["user-agent"]


def test_ui_app_by_cookie_alone(web_ctx):
    from tests.ayudas import entrar
    crear_usuario(web_ctx, "c@x.com", con_ajustes=True)
    cl = entrar(web_ctx, web_ctx.cliente(), "c@x.com")
    cl.cookies.set(app_nativa.COOKIE_APP, "android/1.0")
    assert cl.get("/data.json").json()["ui"]["app"] is True   # default WebView UA, cookie only
    cl.cookies.set(app_nativa.COOKIE_APP, "basura")
    assert "app" not in cl.get("/data.json").json()["ui"]
    cl.cookies.delete(app_nativa.COOKIE_APP)
    assert "app" not in cl.get("/data.json").json()["ui"]
