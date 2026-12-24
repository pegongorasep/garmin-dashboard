"""The «Mis datos» delete text says what a person cares about, and mentions GitHub / coach lines only when they apply."""
from ayudas import post_grupos as post, sesion_grupos
from web.modelos import Coach, Usuario


def pagina(cl):
    r = cl.get("/privacidad/mis-datos")
    assert r.status_code == 200
    return r.text


def test_texto_para_una_persona_normal(web_ctx):
    cl = sesion_grupos(web_ctx, "a@x.com")
    html = pagina(cl)
    for dicho in ("caminatas", "foto", "sellos", "prendas", "grupos", "chat"):
        assert dicho in html
    assert "GitHub" not in html and "coach" not in html.lower().split("borrar mi cuenta", 1)[1]


def test_con_repo_menciona_github(web_ctx):
    cl = sesion_grupos(web_ctx, "a@x.com")
    with web_ctx.sesiones() as db:
        db.query(Usuario).filter_by(correo="a@x.com").one().repo = "ana/garmin"
        db.commit()
    assert "repo de GitHub" in pagina(cl)


def test_con_coach_menciona_los_accesos(web_ctx):
    cl = sesion_grupos(web_ctx, "a@x.com")
    sesion_grupos(web_ctx, "b@x.com")
    with web_ctx.sesiones() as db:
        a, b = (db.query(Usuario).filter_by(correo=f"{x}@x.com").one().id for x in "ab")
        db.add(Coach(atleta_id=a, coach_id=b))
        db.commit()
    assert "accesos de coach" in pagina(cl)
