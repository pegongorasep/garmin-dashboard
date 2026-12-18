"""Public pages Google Play needs: the app section of /privacidad and /borrar-cuenta, both without a session."""


def test_borrar_cuenta_publica_es_y_en(web_ctx):
    cl = web_ctx.cliente()
    r = cl.get("/borrar-cuenta", headers={"Accept-Language": "es"})
    assert r.status_code == 200
    assert "Borrar tu cuenta de Ahí la Llevas" in r.text and "pedro@example.com" in r.text
    assert "/privacidad/mis-datos" in r.text and "Qué se conserva" in r.text
    r = cl.get("/borrar-cuenta", headers={"Accept-Language": "en"})
    assert r.status_code == 200
    assert "Delete your Ahí la Llevas account" in r.text and "What is kept" in r.text


def test_privacidad_seccion_app_y_liga(web_ctx):
    cl = web_ctx.cliente()
    es = cl.get("/privacidad", headers={"Accept-Language": "es"})
    assert es.status_code == 200 and "App móvil (Android)" in es.text and "Firebase Cloud Messaging" in es.text
    assert 'href="/borrar-cuenta"' in es.text
    en = cl.get("/privacidad", headers={"Accept-Language": "en"})
    assert en.status_code == 200 and "Mobile app (Android)" in en.text and "Google Maps" in en.text
