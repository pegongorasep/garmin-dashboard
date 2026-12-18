"""Viajes V1 (docs/PLAN_VIAJES.md): el interruptor decide quién ve la barra Viajes | Entreno y `ui.entreno`."""
from datetime import date

from ayudas import crear_usuario
from web import auth, datos_prueba, interruptor, primer_inicio
from web.modelos import ActividadManual, Consentimiento, DatoGarmin, Usuario
from web.privacidad import VERSION_AVISO


def _sesion(ctx, correo, **campos):
    with ctx.sesiones() as db:
        u = Usuario(correo=correo, nombre="Ana", apellido="Prueba", **campos)
        db.add(u)
        db.flush()
        db.add(Consentimiento(usuario_id=u.id, version_aviso=VERSION_AVISO))
        datos_prueba.completar_perfil(db, u, "P")
        db.commit()
        return u.id, auth.crear_sesion(db, u)


def _cliente(ctx, valor):
    cl = ctx.cliente()
    cl.cookies.set(auth.COOKIE_SESION, valor)
    return cl


def test_la_regla_del_interruptor():
    normal, admin, prueba = (Usuario(correo=c, es_admin=a) for c, a in (("n@ejemplo.com", False), ("a@ejemplo.com", True), ("p@prueba.test", False)))
    assert [interruptor.viajes(u) for u in (normal, admin, prueba)] == [True, True, True]   # V7: todos


def test_sin_interruptor_la_app_es_igual_que_antes(web_ctx, regla_vieja):
    _, valor = _sesion(web_ctx, "normal@ejemplo.com")
    cl = _cliente(web_ctx, valor)
    ui = cl.get("/data.json").json()["ui"]
    assert "nav" not in ui and "entreno" not in ui and "entreno_plan" not in ui and ui["modo"] == "completo"
    assert "data-nav" not in cl.get("/").text and "data-entreno" not in cl.get("/").text


def test_con_interruptor_sale_nav_y_data_nav(web_ctx):
    _, valor = _sesion(web_ctx, "jefe@ejemplo.com", es_admin=True)
    cl = _cliente(web_ctx, valor)
    ui = cl.get("/data.json").json()["ui"]
    assert ui["nav"] == "viajes" and ui["entreno"] is False and ui["entreno_plan"] is False
    assert 'data-nav="viajes"' in cl.get("/").text and "data-entreno" not in cl.get("/").text


def test_el_interruptor_gana_al_modo_sencillo(web_ctx):
    _, valor = _sesion(web_ctx, "sencillo@prueba.test", uso="sencillo")
    ui = _cliente(web_ctx, valor).get("/data.json").json()["ui"]
    assert ui["nav"] == "viajes" and ui["modo"] == "completo"
    assert "data-modo" not in _cliente(web_ctx, valor).get("/").text


_n = [0]


def _entreno(ctx, plan=False, **filas):
    _n[0] += 1
    uid = crear_usuario(ctx, f"e{_n[0]}@ejemplo.com")
    with ctx.sesiones() as db:
        for f in filas.get("manuales", []):
            db.add(ActividadManual(usuario_id=uid, fecha=date(2026, 12, 1), duracion_s=1800, tipo=f))
        for n, tipo in enumerate(filas.get("garmin", [])):
            db.add(DatoGarmin(usuario_id=uid, tipo="actividad", clave=str(n), contenido={"activityType": {"typeKey": tipo}}))
        db.commit()
        return primer_inicio.entreno(db, db.get(Usuario, uid), plan)


def test_entreno_solo_caminatas_no_cuenta(web_ctx):
    assert _entreno(web_ctx) is False
    assert _entreno(web_ctx, manuales=["caminar"], garmin=["walking"]) is False


def test_entreno_con_corrida_gimnasio_o_plan(web_ctx):
    assert _entreno(web_ctx, garmin=["walking", "running"]) is True
    assert _entreno(web_ctx, manuales=["caminar", "gimnasio"]) is True
    assert _entreno(web_ctx, plan=True) is True


# V6: menú ☰, letra para todos y primer inicio sin preguntas

def _urls(ui):
    return [i["url"] for i in ui["menu"]]


def test_menu_viajes_con_y_sin_plan(web_ctx):
    _, valor = _sesion(web_ctx, "jefe6@ejemplo.com", es_admin=True)
    esperado = ["/perfil", "/ajustes", "/notificaciones", "/#monito", "/aprende", "/instalar?ver=1", "/salir"]
    with web_ctx.sesiones() as db:
        u = db.query(Usuario).filter_by(correo="jefe6@ejemplo.com").one()
        con_plan = primer_inicio.tiene_plan(db, u)
    ui_p = _cliente(web_ctx, valor).get("/data.json").json()["ui"]
    assert ("/plan/nuevo" in _urls(ui_p)) == (not con_plan)
    assert [u for u in _urls(ui_p) if u != "/plan/nuevo"] == esperado
    assert ui_p["menu_admin"]["items"]   # el bloque de admin de siempre


def test_menu_viajes_sin_plan_ofrece_hacerlo_y_con_plan_no(web_ctx):
    from web import calculo
    sin = [i["url"] for i in calculo.menu_de("es", "viajes_plan")]
    con = [i["url"] for i in calculo.menu_de("es", "viajes")]
    assert sin.index("/plan/nuevo") == con.index("/aprende") and "/plan/nuevo" not in con


def test_sin_interruptor_el_menu_es_el_de_hoy(web_ctx, regla_vieja):
    from web import calculo
    _, valor = _sesion(web_ctx, "normal6@ejemplo.com")
    ui = _cliente(web_ctx, valor).get("/data.json").json()["ui"]
    assert ui["menu"] == calculo.menu_de("es") and "menu_admin" not in ui and "letra" not in ui


def test_letra_para_quien_tiene_el_interruptor(web_ctx, regla_vieja):
    _, valor = _sesion(web_ctx, "letra6@prueba.test", letra="grande")
    cl = _cliente(web_ctx, valor)
    assert cl.get("/data.json").json()["ui"]["letra"] == "grande"
    assert 'data-letra="grande"' in cl.get("/").text
    assert 'data-letra="grande"' in cl.get("/ajustes").text
    _, otro = _sesion(web_ctx, "sinletra6@ejemplo.com", letra="grande")
    assert "data-letra" not in _cliente(web_ctx, otro).get("/").text


def test_ajustes_trae_el_renglon_de_letra_solo_con_interruptor(web_ctx, regla_vieja):
    _, valor = _sesion(web_ctx, "aj6@prueba.test")
    _, otro = _sesion(web_ctx, "aj6n@ejemplo.com")
    assert "/letra?volver=ajustes" in _cliente(web_ctx, valor).get("/ajustes").text
    assert "/letra?volver=ajustes" not in _cliente(web_ctx, otro).get("/ajustes").text
    cl = _cliente(web_ctx, valor)
    pag = cl.get("/letra?volver=ajustes").text
    assert 'name="volver" value="ajustes"' in pag
    from tests.test_web_perfil import csrf_de
    r = cl.post("/letra", data={"csrf": csrf_de(pag), "letra": "muy_grande", "volver": "ajustes"})
    assert r.status_code == 303 and r.headers["location"] == "/ajustes"


def test_primer_inicio_con_interruptor_va_a_instalar_y_sin_el_a_modo(web_ctx, regla_vieja):
    from tests.test_web_perfil import enviar, usuario_sin_nombre
    _, cl = usuario_sin_nombre(web_ctx, "p6@prueba.test")
    assert enviar(cl).headers["location"] == "/instalar?siguiente=/"
    _, cl2 = usuario_sin_nombre(web_ctx, "p6@ejemplo.com")
    assert enviar(cl2).headers["location"] == "/modo?primera=1"
