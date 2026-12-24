"""«¿Es tu primera vez en Ahí la Llevas?» (web/registro_nuevo.py): no sign-in creates an account without the answer."""
import json
from datetime import timedelta

from tests.ayudas import codigo_de, crear_usuario, csrf_de, post
from tests.test_web_apple import JWK as APPLE_NATIVE_JWK, fresh as nonce_app, sign as sign_apple_native
from tests.test_web_apple_web import post as apple_post, setup as apple_setup, start as apple_start, token as apple_token
from tests.test_web_google import activar, empezar, inv, vuelta
from web import auth
from web.modelos import RegistroPendiente, Usuario, ahora

UA = {"user-agent": "Mozilla/5.0 AhiLaLlevasApp/1.0 (ios)"}


def n_usuarios(ctx, correo):
    with ctx.sesiones() as db:
        return db.query(Usuario).filter_by(correo=correo).count()


def responder(cl, url, paso, **campos):
    return cl.post(f"{url}/{paso}", data={"csrf": csrf_de(cl.get(url).text), **campos})


def con_google(ctx, cl, correo="nueva@x.com", sub="sub-1", **q):
    activar(ctx, email=correo, sub=sub)
    r = vuelta(cl, empezar(ctx, cl, **q))
    assert r.status_code == 303 and r.headers["location"].startswith("/cuenta/nueva/")
    return r.headers["location"]


def con_apple(ctx, cl, correo="nuevo@x.com", sub="web.sub.1"):
    apple_setup(ctx)
    state, nonce = apple_start(ctx, cl)
    r = apple_post(cl, state, apple_token(nonce, sub=sub, email=correo))
    r = cl.get(r.headers["location"])
    assert r.status_code == 303 and r.headers["location"].startswith("/cuenta/nueva/")
    return r.headers["location"]


def codigo_a(ctx, cl, correo, codigo=None):
    return cl.post("/entrar/codigo", data={"csrf": csrf_de(cl.get("/entrar").text), "correo": correo, "codigo": codigo or codigo_de(ctx)})


def con_correo(ctx, cl, correo="nuevo@x.com"):
    post(cl, "/entrar", correo=correo)
    r = codigo_a(ctx, cl, correo)
    assert r.status_code == 303 and r.headers["location"].startswith("/cuenta/nueva/")
    return r.headers["location"]


def tengo_cuenta(cl, url):
    r = responder(cl, url, "tengo")
    assert r.status_code == 303 and r.headers["location"] == url + "/entrar"
    assert cl.get(url + "/entrar").status_code == 200


def probar_vieja_por_codigo(ctx, cl, correo_viejo):
    """The «Ya tengo cuenta» form: a code to the old account's email (never creating anything), then the code."""
    r = cl.post("/entrar", data={"csrf": csrf_de(cl.get("/entrar").text), "correo": correo_viejo, "existente": "1"})
    assert r.status_code == 200
    return codigo_a(ctx, cl, correo_viejo)


# --- the question appears instead of creating ---

def test_correo_muestra_la_pregunta_y_no_crea(web_ctx):
    cl = web_ctx.cliente()
    url = con_correo(web_ctx, cl)
    assert n_usuarios(web_ctx, "nuevo@x.com") == 0
    html = cl.get(url).text
    assert "primera vez" in html and "Sí, soy nuevo" in html and "Ya tengo cuenta" in html


def test_google_muestra_la_pregunta_y_no_crea(web_ctx):
    con_google(web_ctx, web_ctx.cliente())
    assert n_usuarios(web_ctx, "nueva@x.com") == 0


def test_apple_web_muestra_la_pregunta_y_no_crea(web_ctx):
    con_apple(web_ctx, web_ctx.cliente())
    assert n_usuarios(web_ctx, "nuevo@x.com") == 0


def test_cuenta_existente_entra_sin_pregunta(web_ctx):
    crear_usuario(web_ctx, "viejo@x.com")
    cl = web_ctx.cliente()
    post(cl, "/entrar", correo="viejo@x.com")
    r = codigo_a(web_ctx, cl, "viejo@x.com")
    assert r.status_code == 303 and not r.headers["location"].startswith("/cuenta/nueva")


def test_cuentas_de_prueba_no_reciben_la_pregunta(web_ctx):
    cl = web_ctx.cliente()
    post(cl, "/entrar", correo="p@prueba.test")
    r = codigo_a(web_ctx, cl, "p@prueba.test")
    assert r.status_code == 303 and not r.headers["location"].startswith("/cuenta/nueva") and auth.COOKIE_SESION in r.headers["set-cookie"]
    activar(web_ctx, email="g@prueba.test", sub="sg")
    r = vuelta(cl, empezar(web_ctx, cl))
    assert r.status_code == 303 and not r.headers["location"].startswith("/cuenta/nueva")


# --- «Sí, soy nuevo» ---

def test_soy_nuevo_crea_y_entra(web_ctx):
    cl = web_ctx.cliente()
    url = con_correo(web_ctx, cl)
    r = responder(cl, url, "crear")
    assert r.status_code == 303 and auth.COOKIE_SESION in r.headers["set-cookie"]
    assert n_usuarios(web_ctx, "nuevo@x.com") == 1
    responder(cl, url, "crear")   # a second answer creates nothing
    assert n_usuarios(web_ctx, "nuevo@x.com") == 1


def test_soy_nuevo_con_invitacion_la_gasta_solo_al_responder(web_ctx):
    t = inv(web_ctx)
    cl = web_ctx.cliente()
    post(cl, f"/invitacion/{t}", correo="nuevo@x.com")
    url = codigo_a(web_ctx, cl, "nuevo@x.com").headers["location"]
    with web_ctx.sesiones() as db:
        assert auth.invitacion_vigente(db, t) is not None and auth.buscar_por_correo(db, "nuevo@x.com") is None
    assert responder(cl, url, "crear").status_code == 303
    with web_ctx.sesiones() as db:
        assert auth.invitacion_vigente(db, t) is None and auth.buscar_por_correo(db, "nuevo@x.com") is not None


def test_google_soy_nuevo_guarda_el_sub(web_ctx):
    cl = web_ctx.cliente()
    assert responder(cl, con_google(web_ctx, cl), "crear").status_code == 303
    with web_ctx.sesiones() as db:
        assert auth.buscar_por_correo(db, "nueva@x.com").google_sub == "sub-1"


def test_apple_con_correo_oculto_ofrece_agregar_un_correo(web_ctx):
    cl = web_ctx.cliente()
    url = con_apple(web_ctx, cl, correo="oculto@privaterelay.appleid.com")
    r = responder(cl, url, "crear")
    assert r.status_code == 200 and "Agregar correo" in r.text and auth.COOKIE_SESION in r.headers["set-cookie"]
    r = responder(cl, url, "correo", accion="agregar")
    assert r.status_code == 303 and r.headers["location"] == "/cuenta/formas"


def test_apple_con_correo_oculto_ahora_no_sigue_al_inicio(web_ctx):
    cl = web_ctx.cliente()
    url = con_apple(web_ctx, cl, correo="oculto@privaterelay.appleid.com")
    responder(cl, url, "crear")
    r = responder(cl, url, "correo", accion="ahora_no")
    assert r.status_code == 303 and r.headers["location"] in ("/", "/instalar?siguiente=/")


def test_apple_con_correo_normal_no_pregunta_por_correo(web_ctx):
    cl = web_ctx.cliente()
    r = responder(cl, con_apple(web_ctx, cl), "crear")
    assert r.status_code == 303


# --- «Ya tengo cuenta» ---

def test_ya_tengo_cuenta_con_google_nuevo_liga_el_sub_a_la_vieja(web_ctx):
    uid = crear_usuario(web_ctx, "viejo@x.com")
    cl = web_ctx.cliente()
    url = con_google(web_ctx, cl)
    tengo_cuenta(cl, url)
    r = probar_vieja_por_codigo(web_ctx, cl, "viejo@x.com")
    assert r.status_code == 303 and not r.headers["location"].startswith("/cuenta/formas?m=nuevo")
    with web_ctx.sesiones() as db:
        assert db.get(Usuario, uid).google_sub == "sub-1"
        assert auth.buscar_por_correo(db, "nueva@x.com") is None   # no second account
    assert cl.get(url).status_code == 400   # spent


def test_ya_tengo_cuenta_con_correo_nuevo_lo_agrega_a_la_vieja(web_ctx):
    uid = crear_usuario(web_ctx, "viejo@x.com")
    cl = web_ctx.cliente()
    url = con_correo(web_ctx, cl, "otro@x.com")
    tengo_cuenta(cl, url)
    assert probar_vieja_por_codigo(web_ctx, cl, "viejo@x.com").status_code == 303
    with web_ctx.sesiones() as db:
        assert auth.buscar_por_correo(db, "otro@x.com").id == uid
        assert db.query(Usuario).count() == 1


def test_ya_tengo_cuenta_con_apple_nuevo_liga_el_sub(web_ctx):
    uid = crear_usuario(web_ctx, "viejo@x.com")
    cl = web_ctx.cliente()
    url = con_apple(web_ctx, cl, correo="oculto@privaterelay.appleid.com", sub="ap-9")
    tengo_cuenta(cl, url)
    assert probar_vieja_por_codigo(web_ctx, cl, "viejo@x.com").status_code == 303
    with web_ctx.sesiones() as db:
        assert db.get(Usuario, uid).apple_sub == "ap-9"
        assert db.query(Usuario).count() == 1


def test_ya_tengo_cuenta_probando_la_vieja_con_google(web_ctx):
    uid = crear_usuario(web_ctx, "viejo@x.com")
    with web_ctx.sesiones() as db:
        db.get(Usuario, uid).google_sub = "sub-viejo"
        db.commit()
    cl = web_ctx.cliente()
    url = con_apple(web_ctx, cl, correo="oculto@privaterelay.appleid.com", sub="ap-9")
    tengo_cuenta(cl, url)
    activar(web_ctx, email="viejo@x.com", sub="sub-viejo")
    r = vuelta(cl, empezar(web_ctx, cl))
    assert r.status_code == 303 and not r.headers["location"].startswith("/cuenta/nueva")
    with web_ctx.sesiones() as db:
        assert db.get(Usuario, uid).apple_sub == "ap-9"


def test_la_vieja_ya_tiene_otro_google_se_explica(web_ctx):
    uid = crear_usuario(web_ctx, "viejo@x.com")
    with web_ctx.sesiones() as db:
        db.get(Usuario, uid).google_sub = "otro-google"
        db.commit()
    cl = web_ctx.cliente()
    url = con_google(web_ctx, cl)
    tengo_cuenta(cl, url)
    r = probar_vieja_por_codigo(web_ctx, cl, "viejo@x.com")
    assert r.status_code == 303 and r.headers["location"] == "/cuenta/formas?m=nuevo_otro_google"
    assert "otro Google" in cl.get(r.headers["location"]).text
    with web_ctx.sesiones() as db:
        assert db.get(Usuario, uid).google_sub == "otro-google"


def test_sin_elegir_ya_tengo_cuenta_nada_se_liga(web_ctx):
    uid = crear_usuario(web_ctx, "viejo@x.com")
    cl = web_ctx.cliente()
    con_google(web_ctx, cl)
    post(cl, "/entrar", correo="viejo@x.com")   # the old account is proven in the same browser, but «Ya tengo cuenta» was never chosen
    codigo_a(web_ctx, cl, "viejo@x.com")
    with web_ctx.sesiones() as db:
        assert db.get(Usuario, uid).google_sub is None


def test_ya_tengo_cuenta_con_identidad_desconocida_no_crea_otra(web_ctx):
    cl = web_ctx.cliente()
    tengo_cuenta(cl, con_google(web_ctx, cl))
    activar(web_ctx, email="nadie@x.com", sub="sub-x")
    r = vuelta(cl, empezar(web_ctx, cl))
    assert r.status_code == 400 and n_usuarios(web_ctx, "nadie@x.com") == 0


def test_el_formulario_de_ya_tengo_cuenta_no_crea_cuentas(web_ctx):
    cl = web_ctx.cliente()
    url = con_google(web_ctx, cl)
    tengo_cuenta(cl, url)
    cl.post("/entrar", data={"csrf": csrf_de(cl.get("/entrar").text), "correo": "inventado@x.com", "existente": "1"})
    assert n_usuarios(web_ctx, "inventado@x.com") == 0 and not any(e[0] == "inventado@x.com" for e in web_ctx.enviados)


# --- safety ---

def test_otro_navegador_no_puede_usar_el_enlace(web_ctx):
    cl = web_ctx.cliente()
    url = con_google(web_ctx, cl)
    otro = web_ctx.cliente()
    assert otro.get(url).status_code == 400
    assert otro.post(url + "/tengo", data={"csrf": csrf_de(otro.get("/entrar").text)}).status_code == 400
    assert otro.post(url + "/crear", data={"csrf": csrf_de(otro.get("/entrar").text)}).status_code == 400
    assert n_usuarios(web_ctx, "nueva@x.com") == 0


def test_registro_vencido_no_sirve(web_ctx):
    cl = web_ctx.cliente()
    url = con_google(web_ctx, cl)
    with web_ctx.sesiones() as db:
        for p in db.query(RegistroPendiente):
            p.expira = ahora() - timedelta(seconds=1)
        db.commit()
    assert cl.get(url).status_code == 400
    assert responder(cl, url, "crear").status_code == 400 and n_usuarios(web_ctx, "nueva@x.com") == 0


def test_codigo_de_registro_con_cinco_fallos_se_bloquea(web_ctx):
    cl = web_ctx.cliente()
    post(cl, "/entrar", correo="nuevo@x.com")
    buen = codigo_de(web_ctx)
    mal = "000000" if buen != "000000" else "111111"
    for _ in range(5):
        codigo_a(web_ctx, cl, "nuevo@x.com", mal)
    assert codigo_a(web_ctx, cl, "nuevo@x.com", buen).status_code == 400


def test_pedir_codigo_a_un_correo_nuevo_no_crea_cuenta_ni_revela(web_ctx):
    r = post(web_ctx.cliente(), "/entrar", correo="nuevo@x.com")
    assert auth.MENSAJE_LIGA in r.text and n_usuarios(web_ctx, "nuevo@x.com") == 0 and len(web_ctx.enviados) == 1


# --- native apps ---

def api(cl, ruta, **cuerpo):
    return cl.post(ruta, content=json.dumps(cuerpo), headers=UA)


def test_app_correo_nuevo_responde_estado_nuevo_solo_si_anuncia_soporte(web_ctx):
    cl = web_ctx.cliente()
    assert api(cl, "/api/app/codigo", correo="nuevo@x.com", idioma="es", nuevo_ok=True).json() == {"ok": True}
    assert n_usuarios(web_ctx, "nuevo@x.com") == 0
    r = api(cl, "/api/app/entrar", correo="nuevo@x.com", codigo=codigo_de(web_ctx), nuevo_ok=True)
    assert r.status_code == 200 and r.json()["estado"] == "nuevo" and r.json()["url"].startswith("/cuenta/nueva/")
    api(cl, "/api/app/codigo", correo="viejita@x.com", idioma="es")   # an old app (no nuevo_ok) keeps creating directly
    r = api(cl, "/api/app/entrar", correo="viejita@x.com", codigo=codigo_de(web_ctx))
    assert r.json()["sesion"] and n_usuarios(web_ctx, "viejita@x.com") == 1


def webview_de(ctx, respuesta):
    """The app's WebView: app UA + the cookie the native answer told it to set before opening the page."""
    c = respuesta["cookie"]
    assert c["name"] == "registro_nuevo" and c["path"] == "/" and c["max_age"] > 0
    wv = ctx.cliente()
    wv.headers.update(UA)
    wv.cookies.set(c["name"], c["value"])
    return wv


def test_app_flujo_completo_entrega_la_sesion_por_la_liga(web_ctx):
    cl = web_ctx.cliente()
    api(cl, "/api/app/codigo", correo="nuevo@x.com", idioma="es", nuevo_ok=True)
    resp = api(cl, "/api/app/entrar", correo="nuevo@x.com", codigo=codigo_de(web_ctx), nuevo_ok=True).json()
    url = resp["url"]
    assert web_ctx.cliente().get(url).status_code == 400   # a plain browser (no cookie) cannot open it
    wv = webview_de(web_ctx, resp)
    assert "primera vez" in wv.get(url).text
    r = wv.post(url + "/crear", data={"csrf": csrf_de(wv.get(url).text)})
    assert r.status_code == 303 and r.headers["location"].startswith("/app/listo?c=")
    assert wv.get(r.headers["location"]).status_code == 200
    liga = r.headers["location"].split("c=")[1]
    s = api(cl, "/api/app/liga", liga=liga)
    assert s.status_code == 200 and s.json()["sesion"] and s.json()["nuevo"] is True
    assert api(cl, "/api/app/liga", liga=liga).status_code == 400   # one use


def test_app_ya_tengo_cuenta_por_codigo_entrega_la_sesion_de_la_vieja(web_ctx):
    uid = crear_usuario(web_ctx, "viejo@x.com")
    cl = web_ctx.cliente()
    api(cl, "/api/app/codigo", correo="otro@x.com", idioma="es", nuevo_ok=True)
    resp = api(cl, "/api/app/entrar", correo="otro@x.com", codigo=codigo_de(web_ctx), nuevo_ok=True).json()
    url = resp["url"]
    wv = webview_de(web_ctx, resp)
    html = wv.get(url + "/entrar")   # not chosen yet: refused
    assert html.status_code == 400
    wv.get(url)
    tengo_cuenta(wv, url)
    r = probar_vieja_por_codigo(web_ctx, wv, "viejo@x.com")
    assert r.status_code == 303 and r.headers["location"].startswith("/app/listo?c=")
    assert api(cl, "/api/app/liga", liga=r.headers["location"].split("c=")[1]).status_code == 200
    with web_ctx.sesiones() as db:
        assert auth.buscar_por_correo(db, "otro@x.com").id == uid


def test_ataque_enlace_reenviado_a_otro_webview_de_la_app(web_ctx):
    """The attacker's own app registration, link forwarded to a victim whose app WebView has the app UA but NOT the cookie."""
    uid = crear_usuario(web_ctx, "victima@x.com")
    atacante = web_ctx.cliente()
    api(atacante, "/api/app/codigo", correo="atacante@x.com", idioma="es", nuevo_ok=True)
    resp = api(atacante, "/api/app/entrar", correo="atacante@x.com", codigo=codigo_de(web_ctx), nuevo_ok=True).json()
    victima = web_ctx.cliente()
    victima.headers.update(UA)
    assert victima.get(resp["url"]).status_code == 400
    assert victima.post(resp["url"] + "/tengo", data={"csrf": csrf_de(victima.get("/entrar").text)}).status_code == 400
    # even proving the victim's own account in that WebView attaches nothing
    post(victima, "/entrar", correo="victima@x.com")
    codigo_a(web_ctx, victima, "victima@x.com")
    with web_ctx.sesiones() as db:
        assert auth.buscar_por_correo(db, "atacante@x.com") is None
        assert db.get(Usuario, uid) is not None and db.query(Usuario).count() == 1


def test_la_pagina_de_ya_tengo_cuenta_dice_que_se_va_a_agregar(web_ctx):
    cl = web_ctx.cliente()
    url = con_google(web_ctx, cl)
    tengo_cuenta(cl, url)
    assert "entrar también con este Google (nueva@x.com)" in cl.get(url + "/entrar").text


def test_app_apple_nuevo_responde_estado_nuevo_y_la_vieja_app_crea(web_ctx):
    cl = web_ctx.cliente()
    web_ctx.app.state.apple_jwks = lambda: {"keys": [APPLE_NATIVE_JWK]}
    n = nonce_app(cl)
    r = cl.post("/api/app/apple", content=json.dumps({"identity_token": sign_apple_native(n), "nonce": n, "nuevo_ok": True}), headers=UA)
    assert r.json()["estado"] == "nuevo" and n_usuarios(web_ctx, "a@privaterelay.appleid.com") == 0
    n = nonce_app(cl)
    r = cl.post("/api/app/apple", content=json.dumps({"identity_token": sign_apple_native(n), "nonce": n}), headers=UA)
    assert r.json()["sesion"] and n_usuarios(web_ctx, "a@privaterelay.appleid.com") == 1


def test_app_google_nuevo_responde_estado_nuevo(web_ctx):
    activar(web_ctx, email="g@x.com", sub="sg")
    cl = web_ctx.cliente()
    n = cl.get("/api/app/nonce").json()["nonce"]
    web_ctx.nonce = n
    import jwt
    from tests.test_web_google import LLAVE
    import time
    tok = jwt.encode({"iss": "https://accounts.google.com", "aud": "cid", "exp": int(time.time()) + 300, "sub": "sg", "email": "g@x.com",
                      "email_verified": True, "nonce": n}, LLAVE, algorithm="RS256", headers={"kid": "k1"})
    r = cl.post("/api/app/google", content=json.dumps({"id_token": tok, "nonce": n, "nuevo_ok": True}), headers=UA)
    assert r.json()["estado"] == "nuevo" and n_usuarios(web_ctx, "g@x.com") == 0


def test_group_invitation_survives_sign_up_and_first_start(web_ctx):
    """B: a signed-out visitor opens a group link, signs up, finishes the profile and lands on that group's join screen."""
    from tests.ayudas import crear, liga, sesion_grupos
    a = sesion_grupos(web_ctx, "dueno@x.com")
    token = liga(a, crear(a))
    cl = web_ctx.cliente()
    r = cl.get(f"/grupos/unirse/{token}")
    assert r.status_code == 303 and r.headers["location"] == "/entrar"   # no 401 in the console for a visitor
    url = con_correo(web_ctx, cl, "invitado@x.com")
    r = responder(cl, url, "crear")
    assert r.status_code == 303 and r.headers["location"] == "/"   # first-start steps still come first
    r = cl.get("/")
    assert r.status_code == 303 and r.headers["location"] == "/perfil"
    r = cl.post("/perfil", data={"csrf": csrf_de(cl.get("/perfil").text), "nombre": "Beto", "apellido": "Paz", "acepto": "on"})
    assert r.status_code == 303 and r.headers["location"] == "/"   # simulation 2: no install prompt in the invitation flow
    r = cl.get("/")
    assert r.status_code == 303 and r.headers["location"] == f"/grupos/unirse/{token}?auto=1", r.headers.get("location")
    r = cl.get(f"/grupos/unirse/{token}?auto=1")   # just signed up through this link: joins without a second tap
    assert r.status_code == 303 and r.headers["location"].endswith("?entro=1")
    page = cl.get(r.headers["location"])
    assert "Los Fieras" in page.text and "Entraste al grupo" in page.text


def test_auto_join_only_for_the_cookie_of_that_invitation(web_ctx):
    """A signed-in person who opens a link (or adds `auto=1` by hand) still sees the «Unirme» page: no cookie of that link, no auto-join."""
    from tests.ayudas import crear, liga, sesion_grupos
    a = sesion_grupos(web_ctx, "dueno2@x.com")
    token = liga(a, crear(a))
    b = sesion_grupos(web_ctx, "otra@x.com")
    r = b.get(f"/grupos/unirse/{token}?auto=1")
    assert r.status_code == 200 and "Los Fieras" in r.text


# --- the page language chosen before the account exists is saved on the account ---

def test_cuenta_nueva_guarda_el_idioma_de_la_pagina(web_ctx):
    cl = web_ctx.cliente()
    cl.cookies.set("idioma", "en")
    post(cl, "/entrar", correo="kevin@x.com")
    url = codigo_a(web_ctx, cl, "kevin@x.com", _codigo_en(web_ctx)).headers["location"]
    r = responder(cl, url, "crear")
    assert r.status_code == 303
    with web_ctx.sesiones() as db:
        assert db.query(Usuario).filter_by(correo="kevin@x.com").one().idioma == "en"


def test_entrar_sin_idioma_guardado_lo_toma_de_la_pagina(web_ctx):
    crear_usuario(web_ctx, "vieja@x.com")
    cl = web_ctx.cliente()
    cl.headers["accept-language"] = "en-US,en;q=0.9"
    post(cl, "/entrar", correo="vieja@x.com")
    assert codigo_a(web_ctx, cl, "vieja@x.com", _codigo_en(web_ctx)).status_code == 303
    with web_ctx.sesiones() as db:
        assert db.query(Usuario).filter_by(correo="vieja@x.com").one().idioma == "en"


def _codigo_en(ctx) -> str:   # the code e-mail is in the page language: take the six digits whatever the words
    import re
    return re.search(r"\b(\d{6})\b", ctx.enviados[-1][2]).group(1)
