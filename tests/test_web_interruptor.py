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
    assert [interruptor.viajes(u) for u in (normal, admin, prueba)] == [False, True, True]


def test_sin_interruptor_la_app_es_igual_que_antes(web_ctx):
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
