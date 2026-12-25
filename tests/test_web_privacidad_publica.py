"""The privacy policy is public (no sign-in), in es/en, linked from the entry page and /reglas, and states the store-facing facts."""


def test_policy_is_public_in_both_languages(web_ctx):
    cl = web_ctx.cliente()
    es = cl.get("/privacidad", headers={"Accept-Language": "es"})
    en = cl.get("/privacidad", headers={"Accept-Language": "en"})
    assert es.status_code == 200 and en.status_code == 200
    for r in (es, en):
        assert "ahilallevas.app@gmail.com" in r.text
    assert "Health Connect" in es.text and "Apple Salud" in es.text and "publicidad" in es.text
    assert "Apple Health" in en.text and "advertising" in en.text and "Chat photos" in en.text
    assert "Fotos del chat" not in en.text


def test_policy_is_linked_from_entry_and_rules(web_ctx):
    cl = web_ctx.cliente()
    assert 'href="/privacidad"' in cl.get("/entrar").text
    assert 'href="/privacidad"' in cl.get("/reglas").text


def test_privacy_page_has_no_escaped_markup_and_no_stray_line(web_ctx):
    cl = web_ctx.cliente()
    for idioma in ("es", "en"):
        html = cl.get("/privacidad", headers={"Accept-Language": idioma}).text
        assert "&lt;" not in html
        assert "<strong>pedro@example.com</strong>" in html
        assert "Datos de Garmin.<" not in html and "Garmin data.<" not in html
