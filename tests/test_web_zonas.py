"""Aprende Z2: «Mis zonas» (/ajustes/zonas): permisos, CSRF, los tres métodos, errores por campo, Garmin gana, sin plan, deshacer."""
from dashboard import validar
from web.modelos import Ajustes, Cambio, DatoGarmin, Usuario
from ayudas import crudo, csrf_de, dar, listo, nuevo

GARMIN = [{"sport": "RUNNING", "maxHeartRateUsed": 185, "restingHeartRateUsed": 50, "zone1Floor": 100, "zone2Floor": 122,
           "zone3Floor": 140, "zone4Floor": 155, "zone5Floor": 170}]


def con_garmin(ctx, uid, zonas=GARMIN):
    with ctx.sesiones() as db:
        db.add(DatoGarmin(usuario_id=uid, tipo="zonas", clave="actual", contenido=zonas))
        db.commit()


def enviar(cl, url="/ajustes/zonas", **campos):
    return cl.post(url, data={"csrf": csrf_de(cl.get(url).text), **campos})


def test_sin_sesion_a_entrar_y_csrf_obligatorio(web_ctx):
    assert web_ctx.cliente().get("/ajustes/zonas").headers["location"] == "/entrar"
    assert web_ctx.cliente().get("/ajustes/zonas/previa").headers["location"] == "/entrar"
    uid, cl = listo(web_ctx)
    assert cl.post("/ajustes/zonas", data={"metodo": "edad", "edad": "40"}).status_code == 403
    assert "zonas" not in (crudo(web_ctx, uid)["perfil"])


def test_por_edad_guarda_y_la_pagina_lo_muestra(web_ctx):
    uid, cl = listo(web_ctx)
    r = enviar(cl, metodo="edad", edad="40")
    assert r.status_code == 303 and r.headers["location"] == "/ajustes/zonas?ok=1"
    p = crudo(web_ctx, uid)["perfil"]
    assert p["zonas"] == {"metodo": "edad"} and p["edad"] == 40
    html = cl.get("/ajustes/zonas").text
    assert 'id="m-edad" value="edad" checked' in html and 'value="40"' in html and "90–108" in html   # 220-40=180: Z1 desde 90
    assert "Zonas: por edad" in cl.get("/historial").text
    assert cl.post("/ajustes/zonas", data={"csrf": csrf_de(cl.get("/ajustes/zonas").text), "metodo": "edad", "edad": "40"}).headers["location"].endswith("ok=sin")


def test_reserva_y_manual(web_ctx):
    uid, cl = listo(web_ctx)
    assert enviar(cl, metodo="reserva", fc_max="185", fc_reposo="52").status_code == 303
    z = crudo(web_ctx, uid)["perfil"]
    assert z["zonas"] == {"metodo": "reserva", "fc_max": 185, "fc_reposo": 52} and z["fc_max"] == 185
    r = enviar(cl, metodo="manual", fc_max_m="186", p1="100", p2="120", p3="140", p4="156", p5="172")
    assert r.status_code == 303
    z = crudo(web_ctx, uid)["perfil"]["zonas"]
    assert z == {"metodo": "manual", "fc_max": 186, "pisos": [100, 120, 140, 156, 172]}
    assert "100–120" in cl.get("/ajustes/zonas").text


def test_formulario_de_navegador_con_todos_los_campos(web_ctx):
    """Un navegador manda todos los campos, también los de los paneles ocultos (vacíos o con otro valor)."""
    uid, cl = listo(web_ctx)
    base = {"edad": "", "fc_max": "", "fc_max_m": "", "fc_reposo": "", "p1": "", "p2": "", "p3": "", "p4": "", "p5": ""}
    assert enviar(cl, **{**base, "metodo": "edad", "edad": "40", "fc_max": "170", "fc_max_m": "171", "fc_reposo": "50",
                         "p1": "90", "p2": "100", "p3": "110", "p4": "120", "p5": "130"}).status_code == 303
    assert crudo(web_ctx, uid)["perfil"]["zonas"] == {"metodo": "edad"}
    assert enviar(cl, **{**base, "metodo": "reserva", "fc_max": "185", "fc_reposo": "52", "fc_max_m": "199", "edad": "33",
                         "p1": "90"}).status_code == 303
    assert crudo(web_ctx, uid)["perfil"]["zonas"] == {"metodo": "reserva", "fc_max": 185, "fc_reposo": 52}
    r = enviar(cl, **{**base, "metodo": "manual", "fc_max": "150", "fc_max_m": "186", "fc_reposo": "52", "p1": "100",
                      "p2": "120", "p3": "140", "p4": "156", "p5": "172"})
    assert r.status_code == 303
    assert crudo(web_ctx, uid)["perfil"]["zonas"] == {"metodo": "manual", "fc_max": 186, "pisos": [100, 120, 140, 156, 172]}
    # el error de cada método sale en su campo y cada campo conserva lo suyo al volver a pintar
    r = enviar(cl, **{**base, "metodo": "reserva", "fc_max": "300", "fc_max_m": "186", "fc_reposo": "52"})
    assert r.status_code == 400 and 'name="fc_max" value="300"' in r.text and 'name="fc_max_m" value="186"' in r.text
    assert r.text.count("entre 120 y 230") == 1
    r = enviar(cl, **{**base, "metodo": "manual", "fc_max": "185", "fc_max_m": "170", "p1": "100", "p2": "120", "p3": "140",
                      "p4": "156", "p5": "172"})
    assert r.status_code == 400 and 'name="fc_max" value="185"' in r.text and 'name="fc_max_m" value="170"' in r.text
    # la previa lee el campo del método elegido
    j = cl.get("/ajustes/zonas/previa", params={**base, "metodo": "reserva", "fc_max": "185", "fc_max_m": "", "fc_reposo": "52"}).json()
    assert j["zonas"] and not j["errores"]
    j = cl.get("/ajustes/zonas/previa", params={**base, "metodo": "manual", "fc_max": "", "fc_max_m": "186", "p1": "100", "p2": "120",
                                                "p3": "140", "p4": "156", "p5": "172"}).json()
    assert j["zonas"] and not j["errores"]


def test_errores_por_campo_sin_guardar(web_ctx):
    uid, cl = listo(web_ctx)
    antes = crudo(web_ctx, uid)
    r = enviar(cl, metodo="edad", edad="5")
    assert r.status_code == 400 and "entre 10 y 99" in r.text and 'value="5"' in r.text
    r = enviar(cl, metodo="reserva", fc_max="300", fc_reposo="20")
    assert r.status_code == 400 and "entre 120 y 230" in r.text and "entre 30 y 110" in r.text
    r = enviar(cl, metodo="manual", fc_max_m="180", p1="100", p2="90", p3="140", p4="156", p5="172")
    assert r.status_code == 400 and "más arriba que la anterior" in r.text
    r = enviar(cl, metodo="manual", fc_max_m="170", p1="100", p2="120", p3="140", p4="156", p5="172")
    assert r.status_code == 400 and "por debajo de tu pulso máximo" in r.text
    assert enviar(cl, metodo="manual", fc_max_m="180", p1="100").status_code == 400
    assert enviar(cl, metodo="raro").status_code == 400
    assert crudo(web_ctx, uid) == antes
    with web_ctx.sesiones() as db:
        assert db.query(Cambio).count() == 0


def test_previa_es_python_y_pide_permiso(web_ctx):
    uid, cl = listo(web_ctx)
    j = cl.get("/ajustes/zonas/previa", params={"metodo": "reserva", "fc_max": "185", "fc_reposo": "52"}).json()
    assert j["errores"] == {} and j["zonas"][0] == {"zona": "Z1", "piso": 118, "techo": 132} and "pulso" in j["nota"]
    j = cl.get("/ajustes/zonas/previa", params={"metodo": "edad", "edad": "40"}).json()
    assert len(j["zonas"]) == 5 and "sin pulsaciones" in j["nota"]
    j = cl.get("/ajustes/zonas/previa", params={"metodo": "edad", "edad": "x"}).json()
    assert j["zonas"] == [] and "edad" in j["errores"]


def test_fc_max_inventada_no_se_presenta_como_suya(web_ctx):
    uid, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:
        a = db.get(Ajustes, uid)
        a.config = {**a.config, "perfil": {**a.config["perfil"], "fc_max": 190}}
        db.commit()
    html = cl.get("/ajustes/zonas").text
    assert 'value="190"' not in html
    with web_ctx.sesiones() as db:
        a = db.get(Ajustes, uid)
        a.config = {**a.config, "perfil": {**a.config["perfil"], "fc_max": 183}}
        db.commit()
    assert 'value="183"' in cl.get("/ajustes/zonas").text


def test_garmin_gana_solo_lectura_y_el_post_no_cambia_nada(web_ctx):
    uid, cl = listo(web_ctx)
    enviar(cl, metodo="reserva", fc_max="185", fc_reposo="52")   # guardado a mano antes de que llegue Garmin
    con_garmin(web_ctx, uid)
    antes = crudo(web_ctx, uid)
    html = cl.get("/ajustes/zonas").text
    assert "Tus zonas vienen de Garmin" in html and "100–122" in html and 'name="metodo"' not in html and "/aprende/zonas" in html
    assert "Se conservan" in html   # lo guardado a mano sigue ahí
    r = cl.post("/ajustes/zonas", data={"csrf": csrf_de(cl.get("/ajustes").text), "metodo": "edad", "edad": "30"})
    assert r.status_code == 303 and crudo(web_ctx, uid) == antes
    assert cl.get("/ajustes/zonas/previa", params={"metodo": "edad", "edad": "30"}).json()["zonas"] == []


def test_sin_ajustes_se_crean_sin_plan_y_no_sale_el_plan_de_ejemplo(web_ctx):
    uid, cl = nuevo(web_ctx)
    with web_ctx.sesiones() as db:
        assert db.get(Ajustes, uid) is None
    r = cl.get("/ajustes/zonas")
    assert r.status_code == 200 and 'name="metodo"' in r.text
    r = cl.post("/ajustes/zonas", data={"csrf": csrf_de(r.text), "metodo": "edad", "edad": "35"})
    assert r.status_code == 303
    with web_ctx.sesiones() as db:
        assert db.get(Usuario, uid).sin_plan is True
        assert db.get(Ajustes, uid).config["perfil"]["zonas"] == {"metodo": "edad"}
    d = cl.get("/data.json").json()
    assert validar.problemas(d) == [] and d["ui"]["sin_plan"] is True and d["plan"]["semanas"] == []
    assert d["ui"]["zonas_url"] == "/ajustes/zonas" and d["ui"]["zonas_origen"] == "edad"
    assert "plan_url" not in d["ui"] or d["ui"]["plan_url"] is None


def test_deshacer_vuelve_a_lo_de_antes(web_ctx):
    uid, cl = listo(web_ctx)
    antes = crudo(web_ctx, uid)
    enviar(cl, metodo="edad", edad="41")
    with web_ctx.sesiones() as db:
        c = db.query(Cambio).one()
        assert c.descripcion.startswith("Zonas:") and c.via == "web"
        cid = c.id
    assert "cómo se calculan tus zonas" in cl.get("/historial").text
    r = cl.post(f"/historial/{cid}/deshacer", data={"csrf": csrf_de(cl.get("/historial").text)})
    assert r.status_code == 303 and crudo(web_ctx, uid) == antes


def test_coach_con_y_sin_acceso(web_ctx):
    uid_a, atleta = listo(web_ctx, "atleta@x.com")
    uid_c, coach = listo(web_ctx, "coach@x.com", con_plan=False)
    for ruta in ("/ajustes/zonas", "/ajustes/zonas/previa"):
        assert coach.get(f"/a/{uid_a}{ruta}").status_code == 404
    assert coach.post(f"/a/{uid_a}/ajustes/zonas", data={"csrf": csrf_de(coach.get("/ajustes/zonas").text), "metodo": "edad", "edad": "40"}).status_code == 404
    dar(atleta, "coach@x.com")
    assert coach.get(f"/a/{uid_a}/ajustes/zonas").status_code == 200
    assert coach.get(f"/a/{uid_a}/ajustes/zonas/previa", params={"metodo": "edad", "edad": "40"}).json()["zonas"]
    html = coach.get(f"/a/{uid_a}/ajustes/zonas").text
    r = coach.post(f"/a/{uid_a}/ajustes/zonas", data={"csrf": csrf_de(html), "metodo": "edad", "edad": "44"})
    assert r.status_code == 303 and r.headers["location"] == f"/a/{uid_a}/ajustes/zonas?ok=1"
    assert crudo(web_ctx, uid_a)["perfil"]["edad"] == 44
    with web_ctx.sesiones() as db:
        assert db.query(Cambio).one().via == "coach"
    assert f"/a/{uid_a}/ajustes/zonas" in coach.get(f"/a/{uid_a}/ajustes").text   # la barra de secciones del coach


def test_entrada_en_la_barra_de_ajustes(web_ctx):
    _, cl = listo(web_ctx)
    assert 'href="/ajustes/zonas"' in cl.get("/ajustes/inicio").text
