"""Request bodies are capped before anything reads them (one small instance: a few big anonymous bodies must not fill it)."""
from web import app as web_app


def test_cap_depends_on_the_route():
    assert web_app.body_cap("/oauth/registro") == web_app.BODY_CAP_DEFAULT
    assert web_app.body_cap("/entrar") == web_app.BODY_CAP_DEFAULT
    assert web_app.body_cap("/api/grupos/7/chat") > 10 * 1024 * 1024       # chat photo (10 MB) plus the multipart wrapping
    assert web_app.body_cap("/api/grupos/7/chat/leido") == web_app.BODY_CAP_DEFAULT
    assert web_app.body_cap("/perfil") > 5 * 1024 * 1024
    assert web_app.body_cap("/cuerpo/subir") > 8 * 1024 * 1024 and web_app.body_cap("/a/3/cuerpo/subir") > 8 * 1024 * 1024
    assert web_app.body_cap("/api/app/actividades") > 8 * 1024 * 1024 and web_app.body_cap("/api/app/sueno") > 8 * 1024 * 1024
    assert web_app.body_cap("/api/app/salida") > 2 * 1024 * 1024
    assert web_app.body_cap("/api/tubo/subida") > 10 * 1024 * 1024
    assert web_app.body_cap("/api/app/codigo") == web_app.BODY_CAP_DEFAULT


def test_declared_body_over_the_cap_is_refused_unread(web_ctx):
    from fastapi.testclient import TestClient
    cl = TestClient(web_ctx.app, base_url="https://ahilallevas.test")
    big = b"x" * (web_app.BODY_CAP_DEFAULT + 1)
    assert cl.post("/oauth/registro", content=big, headers={"content-type": "application/json"}).status_code == 413
    assert cl.post("/entrar", content=big, headers={"content-type": "application/x-www-form-urlencoded"}).status_code == 413
    assert cl.post("/api/app/codigo", content=big, headers={"content-type": "application/json"}).status_code == 413


def test_streamed_body_without_length_stops_at_the_cap(web_ctx):
    from fastapi.testclient import TestClient
    cl = TestClient(web_ctx.app, base_url="https://ahilallevas.test")

    def chunks():
        for _ in range(web_app.BODY_CAP_DEFAULT // 65536 + 2):
            yield b"x" * 65536
    assert cl.post("/oauth/registro", content=chunks(), headers={"content-type": "application/json"}).status_code == 413


def test_ordinary_requests_still_pass(web_ctx):
    from fastapi.testclient import TestClient
    cl = TestClient(web_ctx.app, base_url="https://ahilallevas.test")
    r = cl.post("/oauth/registro", json={"client_name": "Claude", "redirect_uris": ["https://claude.ai/api/mcp/auth_callback"]})
    assert r.status_code == 201
