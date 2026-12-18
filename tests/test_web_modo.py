"""S1: modo sencillo y tamaño de letra en la cuenta."""
from web import modo
from web.modelos import Coach, Usuario
from ayudas import listo, post
from test_web_perfil import enviar, usuario_sin_nombre


def cuenta(ctx, uid):
    with ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        return u.uso, u.letra


def urls(cl, ruta="/data.json"):
    return [i["url"] for i in cl.get(ruta).json()["ui"]["menu"]]




def test_completo_la_primera_vez_va_a_instalar(web_ctx):
    uid, cl = usuario_sin_nombre(web_ctx)
    enviar(cl)
    r = post(cl, "/modo?primera=1", uso="completo", primera="1")
    assert r.headers["location"] == "/instalar?siguiente=/" and cuenta(web_ctx, uid) == (None, None)


def test_cuenta_vieja_no_ve_la_pregunta(web_ctx):
    uid, cl = usuario_sin_nombre(web_ctx)
    enviar(cl)
    assert cl.get("/").headers.get("location") not in ("/modo", "/modo?primera=1")
    r = enviar(cl)   # ya no es la primera vez: guardar el perfil no vuelve a preguntar
    assert r.headers["location"] == "/perfil?ok=1"




def test_valores_raros_caen_al_default(web_ctx):
    uid, cl = listo(web_ctx)
    post(cl, "/modo", uso="otra cosa")
    assert cuenta(web_ctx, uid)[0] is None
    post(cl, "/letra", letra="enorme")
    assert cuenta(web_ctx, uid)[1] is None
    post(cl, "/letra", letra="grande")
    post(cl, "/letra", letra="normal")
    assert cuenta(web_ctx, uid)[1] is None
    assert modo.letra_valida("grande") == "grande" and modo.letra_valida(None) is None and modo.letra_valida("x") is None


def test_modo_exige_sesion_y_csrf(web_ctx):
    cl = web_ctx.cliente()
    assert cl.get("/modo").headers["location"] == "/entrar" and cl.get("/letra").headers["location"] == "/entrar"
    uid, cl = listo(web_ctx)
    assert cl.post("/modo", data={"csrf": "malo", "uso": "sencillo"}).status_code == 403
    assert cuenta(web_ctx, uid) == (None, None)


def test_el_coach_siempre_recibe_completo(web_ctx):
    uid_a, atleta = listo(web_ctx, "a@x.com")
    uid_c, coach = listo(web_ctx, "c@x.com", con_plan=False)
    post(atleta, "/modo", uso="sencillo")
    with web_ctx.sesiones() as db:
        db.add(Coach(atleta_id=uid_a, coach_id=uid_c))
        db.commit()
    ui = coach.get(f"/a/{uid_a}/data.json").json()["ui"]
    assert "modo" not in ui and "letra" not in ui
    assert "/modo" not in urls(coach, f"/a/{uid_a}/data.json") and f"/a/{uid_a}/ajustes" in urls(coach, f"/a/{uid_a}/data.json")


def test_data_json_sin_ui_modo_sigue_valiendo(web_ctx):
    from dashboard import validar
    _, cl = listo(web_ctx)
    datos = cl.get("/data.json").json()
    assert validar.problemas(datos) == []
    datos["ui"].pop("modo")
    assert validar.problemas(datos) == []
    datos["ui"].update(modo="sencillo", letra="muy_grande")
    assert validar.problemas(datos) == []
    datos["ui"].update(modo="raro")
    assert validar.problemas(datos)
    datos["ui"].update(modo="sencillo", letra="enorme")
    assert validar.problemas(datos)


def test_descargar_mis_datos_trae_uso_y_letra(web_ctx):
    from web import cuenta as c
    uid, cl = listo(web_ctx)
    post(cl, "/modo", uso="sencillo")
    post(cl, "/letra", letra="grande")
    with web_ctx.sesiones() as db:
        datos = c.datos_de(db, db.get(Usuario, uid))["cuenta.json"]
    assert datos["uso"] == "sencillo" and datos["letra"] == "grande"
