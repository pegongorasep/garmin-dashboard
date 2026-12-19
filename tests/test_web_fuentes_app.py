"""The «Connect your watch» row of Ajustes: only for the signed-in person inside the Android app (UA marker or `ahi_app` cookie)."""

from ayudas import con_ajustes, sesion

APP_UA = {"user-agent": "Mozilla/5.0 AhiLaLlevasApp/1.0 (android)"}


def test_fila_solo_dentro_de_la_app(ctx):
    cl, uid = sesion(ctx)
    con_ajustes(ctx, uid)
    assert "fuentes-fila" not in cl.get("/ajustes").text                      # plain browser
    h = cl.get("/ajustes", headers=APP_UA).text                               # app UA
    assert 'id="fuentes-fila"' in h and "Conectar tu reloj" in h and "fuentes_app.js" in h
    cl.cookies.set("ahi_app", "android/1.0")
    assert 'id="fuentes-fila"' in cl.get("/ajustes").text                     # app cookie (service worker fetches)
    cl.cookies.set("ahi_app", "otra-cosa")
    assert "fuentes-fila" not in cl.get("/ajustes").text


def test_fila_tambien_sin_plan_y_sin_pistas_en_el_navegador(ctx):
    cl, uid = sesion(ctx)
    h = cl.get("/ajustes", headers=APP_UA).text   # no config saved: the no-plan page
    assert 'id="fuentes-fila"' in h
    assert "fuentes-fila" not in cl.get("/ajustes").text
