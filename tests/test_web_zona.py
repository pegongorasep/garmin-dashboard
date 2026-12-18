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


def test_misma_hora_no_cambia_ni_avisa(web_ctx):
    from web.modelos import Cambio
    uid, cl = listo(web_ctx)
    cl.post("/api/zona", data={"zona": "Europe/Madrid", "csrf": tok(cl)})
    assert cl.post("/api/zona", data={"zona": "America/Merida", "csrf": tok(cl)}).status_code == 200
    merida = _zona(web_ctx, uid)
    assert merida == "America/Merida"
    with web_ctx.sesiones() as db:
        antes = db.query(Cambio).count()
    r = cl.post("/api/zona", data={"zona": "America/Mexico_City", "csrf": tok(cl)})
    assert r.status_code == 204 and not r.content
    assert _zona(web_ctx, uid) == merida
    with web_ctx.sesiones() as db:
        assert db.query(Cambio).count() == antes


def test_coach_no_recibe_ui_zona(web_ctx):
    from ayudas import dar
    uid_a, atleta = listo(web_ctx, "atleta@x.com")
    uid_c, coach = listo(web_ctx, "coach@x.com", con_plan=False)
    dar(atleta, "coach@x.com")
    assert "zona" in atleta.get("/data.json").json()["ui"]
    assert "zona" not in coach.get(f"/a/{uid_a}/data.json").json()["ui"]
