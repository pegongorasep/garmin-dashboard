"""H3: la zona sigue al teléfono (`POST /api/zona`)."""
from ayudas import crudo, listo, tok


def _zona(web_ctx, uid):
    return crudo(web_ctx, uid)["perfil"]["zona_horaria"]


def test_zona_distinta_cambia_y_avisa(web_ctx):
    uid, cl = listo(web_ctx)
    assert cl.get("/data.json").json()["ui"]["zona"] == _zona(web_ctx, uid)
    r = cl.post("/api/zona", data={"zona": "Europe/Madrid", "csrf": tok(cl)})
    assert r.status_code == 200 and r.json() == {"texto": "Cambiamos tu hora a Madrid"}
    assert _zona(web_ctx, uid) == "Europe/Madrid"
    assert cl.get("/data.json").json()["ui"]["zona"] == "Europe/Madrid"


def test_misma_zona_no_escribe(web_ctx):
    uid, cl = listo(web_ctx)
    actual = _zona(web_ctx, uid)
    assert cl.post("/api/zona", data={"zona": actual, "csrf": tok(cl)}).status_code == 204
    from web.modelos import Cambio
    with web_ctx.sesiones() as db:
        assert db.query(Cambio).count() == 0


def test_zona_invalida_csrf_y_sesion(web_ctx):
    uid, cl = listo(web_ctx)
    antes = _zona(web_ctx, uid)
    assert cl.post("/api/zona", data={"zona": "Marte/Base", "csrf": tok(cl)}).status_code == 400
    assert cl.post("/api/zona", data={"zona": "Europe/Madrid"}).status_code == 403   # sin CSRF
    assert _zona(web_ctx, uid) == antes
    otro = web_ctx.cliente()
    assert otro.post("/api/zona", data={"zona": "Europe/Madrid", "csrf": tok(cl)}).status_code in (401, 403)   # sin sesión
