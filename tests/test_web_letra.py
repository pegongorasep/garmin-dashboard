"""Tamaño de letra en la cuenta."""
from web import letra
from web.modelos import Coach, Usuario
from ayudas import listo, post
from test_web_perfil import enviar, usuario_sin_nombre


def cuenta(ctx, uid):
    with ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        return u.letra


def urls(cl, ruta="/data.json"):
    return [i["url"] for i in cl.get(ruta).json()["ui"]["menu"]]




def test_completo_la_primera_vez_va_a_instalar(web_ctx):
    uid, cl = usuario_sin_nombre(web_ctx)
    enviar(cl)
    r = post(cl, "/letra?primera=1", letra="normal", primera="1")
    assert r.headers["location"] == "/instalar?siguiente=/" and cuenta(web_ctx, uid) is None


def test_cuenta_vieja_no_ve_la_pregunta(web_ctx):
    uid, cl = usuario_sin_nombre(web_ctx)
    enviar(cl)
    assert cl.get("/").headers.get("location") not in ("/modo", "/letra?primera=1")
    r = enviar(cl)   # ya no es la primera vez: guardar el perfil no vuelve a preguntar
    assert r.headers["location"] == "/perfil?ok=1"




def test_valores_raros_caen_al_default(web_ctx):
    uid, cl = listo(web_ctx)
    post(cl, "/letra", letra="enorme")
    assert cuenta(web_ctx, uid) is None
    post(cl, "/letra", letra="grande")
    post(cl, "/letra", letra="normal")
    assert cuenta(web_ctx, uid) is None
    assert letra.letra_valida("grande") == "grande" and letra.letra_valida(None) is None and letra.letra_valida("x") is None


def test_letra_exige_sesion_y_csrf(web_ctx):
    cl = web_ctx.cliente()
    assert cl.get("/letra").headers["location"] == "/entrar"
    uid, cl = listo(web_ctx)
    assert cl.post("/letra", data={"csrf": "malo", "letra": "grande"}).status_code == 403
    assert cuenta(web_ctx, uid) is None


def test_el_coach_no_recibe_la_letra_ni_ligas_de_modo(web_ctx):
    uid_a, atleta = listo(web_ctx, "a@x.com")
    uid_c, coach = listo(web_ctx, "c@x.com", con_plan=False)
    with web_ctx.sesiones() as db:
        db.add(Coach(atleta_id=uid_a, coach_id=uid_c))
        db.commit()
    ui = coach.get(f"/a/{uid_a}/data.json").json()["ui"]
    assert "modo" not in ui and "letra" not in ui
    assert "/modo" not in urls(coach, f"/a/{uid_a}/data.json") and f"/a/{uid_a}/ajustes" in urls(coach, f"/a/{uid_a}/data.json")


def test_data_json_con_letra_vale(web_ctx):
    from dashboard import validar
    _, cl = listo(web_ctx)
    datos = cl.get("/data.json").json()
    assert validar.problemas(datos) == [] and "modo" not in datos["ui"]
    datos["ui"].update(letra="muy_grande")
    assert validar.problemas(datos) == []
    datos["ui"].update(letra="enorme")
    assert validar.problemas(datos)


def test_descargar_mis_datos_trae_la_letra(web_ctx):
    from web import cuenta as c
    uid, cl = listo(web_ctx)
    post(cl, "/letra", letra="grande")
    with web_ctx.sesiones() as db:
        datos = c.datos_de(db, db.get(Usuario, uid))["cuenta.json"]
    assert "uso" not in datos and datos["letra"] == "grande"


def test_native_app_skips_the_install_page(web_ctx):
    uid, cl = usuario_sin_nombre(web_ctx)
    enviar(cl)
    browser = cl.get("/instalar?siguiente=/", follow_redirects=False)
    assert browser.status_code == 200
    for ua in ("AhiLaLlevasApp/0.1.0 (ios)", "AhiLaLlevasApp/0.1.0 (android)"):
        r = cl.get("/instalar?siguiente=/", headers={"user-agent": ua}, follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"] == "/"
