"""Cuentas de prueba (`@prueba.test`) desde /admin."""
import re
from datetime import date
from pathlib import Path

import httpx
import pytest
import sqlalchemy as sa

from dashboard import paquete
from web import auth, correo, datos_prueba
from web.config import Settings
from web.modelos import AvisoOculto, Base, DatoGarmin, LigaLogin, Plan, Sincronizacion, Usuario
from ayudas import HOY, csrf_de, listo, post


def admin_listo(ctx):
    return listo(ctx, "pedro@example.com")   # ADMIN_CORREO de la prueba


def cuenta_de(ctx, mail):
    with ctx.sesiones() as db:
        return db.query(Usuario).filter(Usuario.correo == mail).one_or_none()


def liga_en(html):
    return re.search(r"https://ahilallevas\.test(/entrar/liga/[^<\s]+)", html).group(1)


def test_dominio_de_prueba():
    assert auth.es_correo_prueba(" Ana@Prueba.TEST ")
    assert auth.es_correo_prueba("a@otro.test")
    for real in ("a@x.com", "a.test@gmail.com", "a@test.com", "a@mi-test", "sin-arroba.test"):
        assert not auth.es_correo_prueba(real)


def test_a_un_correo_de_prueba_no_se_le_manda_nada(monkeypatch):
    llamadas = []

    def post_falso(*a, **k):
        llamadas.append(k["json"]["to"])
        return httpx.Response(200, request=httpx.Request("POST", "https://api.resend.com/emails"))

    monkeypatch.setattr(httpx, "post", post_falso)
    s = Settings(database_url="sqlite://", resend_api_key="x")
    assert correo.enviar(s, "ana@prueba.test", "a", "b") is False and llamadas == []
    assert correo.enviar(s, "ana@example.com", "a", "b") is True and llamadas == [["ana@example.com"]]


def test_crear_entrar_y_borrar(web_ctx):
    _, cl = admin_listo(web_ctx)
    r = cl.post("/admin/prueba/crear", data={"csrf": csrf_de(cl.get("/admin").text), "nombre": " Ana "})
    assert r.status_code == 200
    u = cuenta_de(web_ctx, "ana@prueba.test")
    assert u is not None and not u.es_admin
    otro = web_ctx.cliente()
    ruta = liga_en(r.text)
    assert post(otro, ruta).status_code == 303
    assert otro.get("/").headers["location"] == "/perfil"   # entra como alguien que recién llega
    assert [para for para, *_ in web_ctx.enviados] == ["pedro@example.com"]   # solo el código con que entró el admin
    assert post(web_ctx.cliente(), ruta).status_code == 400   # un solo uso
    csrf = csrf_de(cl.get("/admin").text)
    for _ in range(auth.LIGAS_POR_HORA + 1):   # sin el límite de las ligas por correo
        liga_en(cl.post("/admin/prueba/liga", data={"csrf": csrf, "id": u.id}).text)
    r2 = cl.post("/admin/prueba/borrar", data={"csrf": csrf, "id": u.id})
    assert "ana@prueba.test borrada" in r2.text
    assert cuenta_de(web_ctx, "ana@prueba.test") is None
    assert otro.get("/privacidad/mis-datos").status_code == 303   # su sesión se fue con la cuenta
    with web_ctx.sesiones() as db:
        assert db.query(LigaLogin).count() == 0


def test_nombre_malo_o_repetido(web_ctx):
    _, cl = admin_listo(web_ctx)
    csrf = csrf_de(cl.get("/admin").text)
    for malo in ("", "a@gmail.com", "ñandú", "-a", "a" * 31, "a b"):
        r = cl.post("/admin/prueba/crear", data={"csrf": csrf, "nombre": malo})
        assert "Usa de 1 a 30" in r.text and "/entrar/liga/" not in r.text
    cl.post("/admin/prueba/crear", data={"csrf": csrf, "nombre": "ana"})
    r = cl.post("/admin/prueba/crear", data={"csrf": csrf, "nombre": "ANA"})
    assert "Ya existe ana@prueba.test" in r.text and "/entrar/liga/" not in r.text
    with web_ctx.sesiones() as db:
        assert db.query(Usuario).count() == 2


def test_nunca_sobre_cuentas_reales_ni_de_admin(web_ctx):
    admin_id, cl = admin_listo(web_ctx)
    real, _ = listo(web_ctx, "b@x.com")
    otro_admin, _ = listo(web_ctx, "jefa@prueba.test")
    with web_ctx.sesiones() as db:
        db.get(Usuario, otro_admin).es_admin = True
        db.commit()
        antes = db.query(LigaLogin).count()
    html = cl.get("/admin").text
    assert 'action="/admin/prueba/liga"' not in html   # ni siquiera se ofrece
    for ident in (admin_id, real, otro_admin, 9999, "x", ""):
        for ruta in ("liga", "borrar"):
            assert cl.post(f"/admin/prueba/{ruta}", data={"csrf": csrf_de(html), "id": ident}).status_code == 404
    with web_ctx.sesiones() as db:
        assert db.query(Usuario).count() == 3 and db.query(LigaLogin).count() == antes


def test_no_admin_recibe_404(web_ctx):
    _, cl = listo(web_ctx, "a@x.com")
    victima, _ = listo(web_ctx, "c@prueba.test")
    csrf = csrf_de(cl.get("/privacidad/mis-datos").text)
    for ruta, datos in (("crear", {"nombre": "z"}), ("liga", {"id": victima}), ("borrar", {"id": victima})):
        assert cl.post(f"/admin/prueba/{ruta}", data={"csrf": csrf, **datos}).status_code == 404
        assert cl.post(f"/admin/prueba/{ruta}", data=datos).status_code == 403   # sin CSRF
    with web_ctx.sesiones() as db:
        assert db.query(Usuario).count() == 2


def test_historial_inventado():
    hoy = date(2026, 11, 26)   # jueves
    for nombre in datos_prueba.HISTORIALES:
        acts, detalles = datos_prueba.inventar_historial(nombre, hoy, "a@prueba.test")
        assert (acts, detalles) == datos_prueba.inventar_historial(nombre, hoy, "a@prueba.test")
        assert len({a["id"] for a in acts}) == len(acts) > 5
        fechas = [a["startTimeLocal"][:10] for a in acts]
        assert max(fechas) < "2026-11-26" and max(fechas) >= "2026-11-23" and min(fechas) >= "2026-09-28"
        # pasa la misma revisión que lo que sube un tubo de verdad
        assert paquete.validar({"esquema": paquete.ESQUEMA, "motor": "x",
                                "archivos": {"activities": acts, "activity_details": detalles}}) == []
        for a in acts:
            assert sum(a[f"hrTimeInZone_{z}"] for z in range(1, 6)) <= a["duration"]
            assert a["activityType"]["typeKey"] != "running" or a["distance"] > 0
    tipos = {a["activityType"]["typeKey"] for a in datos_prueba.inventar_historial("crossfit", hoy, "a")[0]}
    assert tipos == {"running", "hiit"}
    assert datos_prueba.inventar_historial("empezando", hoy, "a")[1]   # trae tramos de trote y caminata


def test_una_cuenta_de_prueba_se_distingue(web_ctx):
    _, cl = admin_listo(web_ctx)
    r = cl.post("/admin/prueba/crear", data={"csrf": csrf_de(cl.get("/admin").text), "nombre": "ana"})
    ruta = liga_en(r.text)
    # con la sesión propia abierta, la liga avisa que se va a cerrar (y abrirla no la gasta)
    aviso = cl.get(ruta).text
    assert "pedro@example.com" in aviso and "ana@prueba.test" in aviso and "Cambiar de cuenta" in aviso
    assert "Cuenta de prueba ·" not in cl.get("/").text
    otro = web_ctx.cliente()
    assert "Cambiar de cuenta" not in otro.get(ruta).text   # sin otra sesión (incógnito), como siempre
    assert post(otro, ruta).status_code == 303
    perfil = otro.get("/perfil").text
    assert 'value="Ana"' in perfil and 'value="Prueba"' in perfil and "given-name" not in perfil
    assert "Cuenta de prueba · ana@prueba.test" in perfil
    assert post(otro, "/perfil", nombre="Ana", apellido="Prueba", acepto="on").status_code == 303
    assert 'id="barra-prueba"' in otro.get("/").text
    assert otro.get("/").text.count('<body class="cargando-app"><div id="barra-prueba">') == 1   # la franja convive con la pantalla de carga


def test_liga_de_la_misma_cuenta_no_avisa(web_ctx):
    uid, cl = admin_listo(web_ctx)
    with web_ctx.sesiones() as db:
        token = auth.crear_liga(db, db.get(Usuario, uid))
    assert "Cambiar de cuenta" not in cl.get(f"/entrar/liga/{token}").text
    assert "given-name" in cl.get("/perfil").text


# --- llenar, reiniciar y «llega una corrida» ---

TODAS = {p: "1" for p in datos_prueba.PARTES}


def cuenta_nueva(ctx, cl, nombre="ana"):
    """(usuario, cliente con la sesión de esa cuenta de prueba)."""
    r = cl.post("/admin/prueba/crear", data={"csrf": csrf_de(cl.get("/admin").text), "nombre": nombre})
    suyo = ctx.cliente()
    post(suyo, liga_en(r.text))
    return cuenta_de(ctx, f"{nombre}@prueba.test"), suyo


def accion(cl, ruta, u, **campos):
    return cl.post(f"/admin/prueba/{ruta}", data={"csrf": csrf_de(cl.get("/admin").text), "id": u.id, **campos})


def semana_actual(cl):
    d = cl.get("/data.json").json()
    return d, d["semanas_hoy"][d["semana_hoy_idx"]]


@pytest.mark.parametrize("historial", list(datos_prueba.HISTORIALES))
@pytest.mark.parametrize("dia", [23, 25, 29])   # lunes, miércoles y domingo
def test_llenar_todo_deja_una_semana_a_medias(web_ctx, historial, dia):
    _, cl = admin_listo(web_ctx)
    web_ctx.app.state.reloj = lambda: HOY.replace(day=dia)
    u, suyo = cuenta_nueva(web_ctx, cl)
    r = accion(cl, "llenar", u, historial=historial, **TODAS)
    assert "datos listos" in r.text
    assert suyo.get("/").status_code == 200   # el perfil quedó completo: directo a Hoy
    d, semana = semana_actual(suyo)
    assert not d["ui"]["sin_plan"] and semana["n"] == 4 and d["composicion"]["mediciones"]
    barras = d["ui"]["primer_inicio"]["barras"]
    assert barras["llave"] == u.id and barras["vista"] == "compacta"   # con llave hay celebración; compacta: la semana se ve
    assert d["hoy"]["semaforo"]["color"] == "sin_datos"   # invented watch nights are not phone nights
    pasadas = [s for s in d["semanas_hoy"] if s.get("n") in (1, 2, 3)]
    assert [s["plan"]["hechas"] for s in pasadas] == [s["plan"]["total"] for s in pasadas]
    assert semana["plan"]["hechas"] < semana["plan"]["total"]


@pytest.mark.parametrize("historial", list(datos_prueba.HISTORIALES))
def test_llega_una_corrida_cumple_sesiones_hasta_completar(web_ctx, historial):
    _, cl = admin_listo(web_ctx)
    web_ctx.app.state.reloj = lambda: HOY
    u, suyo = cuenta_nueva(web_ctx, cl)
    accion(cl, "llenar", u, historial=historial, **TODAS)
    _, semana = semana_actual(suyo)
    hechas, total = semana["plan"]["hechas"], semana["plan"]["total"]
    for n in range(hechas + 1, total + 1):
        assert "llegó la corrida" in accion(cl, "corrida", u).text
        assert semana_actual(suyo)[1]["plan"]["hechas"] == n
    assert "ya completó la semana" in accion(cl, "corrida", u).text


def test_llenar_solo_lo_marcado(web_ctx):
    _, cl = admin_listo(web_ctx)
    web_ctx.app.state.reloj = lambda: HOY
    u, suyo = cuenta_nueva(web_ctx, cl)
    assert "no tiene plan" in accion(cl, "corrida", u).text
    assert "Marca al menos" in accion(cl, "llenar", u, historial="constante").text
    assert accion(cl, "llenar", u, historial="otro", inbody="1").status_code == 422

    def tipos():
        with web_ctx.sesiones() as db:
            return {t for (t,) in db.query(DatoGarmin.tipo).filter(DatoGarmin.usuario_id == u.id).distinct()}

    accion(cl, "llenar", u, historial="constante", inbody="1")
    assert tipos() == set()
    accion(cl, "llenar", u, historial="constante", salud="1")
    assert tipos() == {"dia", "sueno", "hrv"}
    accion(cl, "llenar", u, historial="constante", corridas="1")
    accion(cl, "llenar", u, historial="crossfit", entrenos="1")
    d = suyo.get("/data.json").json()
    assert d["ui"]["sin_plan"] and d["composicion"]["mediciones"]

    def actividades():
        with web_ctx.sesiones() as db:
            return sorted(f.contenido["activityType"]["typeKey"] for f in
                          db.query(DatoGarmin).filter(DatoGarmin.usuario_id == u.id, DatoGarmin.tipo == "actividad"))

    antes = actividades()
    assert set(antes) == {"running", "hiit"}
    accion(cl, "llenar", u, historial="constante", entrenos="1")   # reemplaza los entrenos y no toca las corridas
    assert actividades().count("running") == antes.count("running") and set(actividades()) == {"running", "strength_training"}
    accion(cl, "llenar", u, historial="constante", plan="1")   # plan sin tocar las corridas
    assert not suyo.get("/data.json").json()["ui"]["sin_plan"]


def test_reiniciar_no_deja_nada_y_conserva_la_sesion(web_ctx):
    _, cl = admin_listo(web_ctx)
    web_ctx.app.state.reloj = lambda: HOY
    u, suyo = cuenta_nueva(web_ctx, cl)
    accion(cl, "llenar", u, historial="constante", **TODAS)
    suyo.get("/data.json")
    assert post(suyo, "/grupos/nuevo", nombre="Prueba").status_code == 303
    with web_ctx.sesiones() as db:
        db.add(Sincronizacion(usuario_id=u.id, tipo="normal"))
        assert db.query(AvisoOculto).filter(AvisoOculto.usuario_id == u.id).count() == 1
        db.commit()
    assert "como recién creada" in accion(cl, "reiniciar", u).text
    assert suyo.get("/").headers["location"] == "/perfil"   # misma sesión, como quien llega
    with web_ctx.sesiones() as db:
        # ninguna tabla guarda ya algo suyo (si aparece una tabla nueva con datos de persona, reiniciar debe borrarla)
        for tabla in Base.metadata.sorted_tables:
            if tabla.name == "sesiones":
                continue
            for col in tabla.columns:
                if any(fk.column.table.name == "usuarios" for fk in col.foreign_keys):
                    n = db.execute(sa.select(sa.func.count()).select_from(tabla).where(col == u.id)).scalar()
                    assert n == 0, f"{tabla.name}.{col.name}"
        limpio = db.get(Usuario, u.id)
        assert limpio.correo == "ana@prueba.test" and limpio.nombre is None and limpio.sensor == "banda" and not limpio.sin_plan


def test_las_acciones_nuevas_solo_sobre_cuentas_de_prueba(web_ctx):
    admin_id, cl = admin_listo(web_ctx)
    real, cl_real = listo(web_ctx, "b@x.com")
    prueba, _ = listo(web_ctx, "c@prueba.test")
    csrf, csrf_real = csrf_de(cl.get("/admin").text), csrf_de(cl_real.get("/privacidad/mis-datos").text)
    for ruta in ("llenar", "reiniciar", "corrida", "record", "carrera", "termina_plan"):
        datos = {"historial": "constante", **TODAS}
        for ident in (admin_id, real):
            assert cl.post(f"/admin/prueba/{ruta}", data={"csrf": csrf, "id": ident, **datos}).status_code == 404
        assert cl_real.post(f"/admin/prueba/{ruta}", data={"csrf": csrf_real, "id": prueba, **datos}).status_code == 404
        assert cl.post(f"/admin/prueba/{ruta}", data={"id": prueba, **datos}).status_code == 403   # sin CSRF
    with web_ctx.sesiones() as db:
        assert db.get(Usuario, real).nombre == "Ana" and db.query(Plan).count() == 3


def test_solo_las_cuentas_de_prueba_usan_el_generador():
    raiz = Path(__file__).parent.parent
    lo_importan = [f.relative_to(raiz).as_posix() for carpeta in ("web", "dashboard", "plan", "scripts")
                   for f in sorted((raiz / carpeta).rglob("*.py"))
                   if f.name != "datos_prueba.py" and re.search(r"^\s*(from|import)\b.*\bdatos_prueba\b", f.read_text(), re.M)]
    assert lo_importan == ["web/cuentas_prueba.py", "web/demo_mundo.py", "scripts/muestra_rediseno.py", "scripts/seed_local.py"]
    # seed script: SQLite dev DB only; sample generator: an in-memory DB of invented people


def test_borrar_una_cuenta_con_datos_respeta_las_llaves_foraneas(web_ctx):
    """Postgres no deja borrar a alguien mientras otra tabla lo apunte; SQLite solo lo exige si se le pide."""
    _, cl = admin_listo(web_ctx)
    web_ctx.app.state.reloj = lambda: HOY
    u, suyo = cuenta_nueva(web_ctx, cl)
    accion(cl, "llenar", u, historial="constante", **TODAS)
    suyo.get("/data.json")
    assert post(suyo, "/grupos/nuevo", nombre="Prueba").status_code == 303
    with web_ctx.sesiones() as db:
        db.add(Sincronizacion(usuario_id=u.id, tipo="normal"))
        db.commit()
    with web_ctx.motor.connect() as con:
        con.exec_driver_sql("PRAGMA foreign_keys=ON")
    assert "borrada" in accion(cl, "borrar", u).text
    assert cuenta_de(web_ctx, "ana@prueba.test") is None


# --- «Completa la semana» y «Completa la semana pasada» ---

def _hechas(suyo, idx_extra=0):
    d = suyo.get("/data.json").json()
    s = d["semanas_hoy"][d["semana_hoy_idx"] + idx_extra]
    return d, s["plan"]["hechas"], s["plan"]["total"], s


@pytest.mark.parametrize("historial", list(datos_prueba.HISTORIALES))
@pytest.mark.parametrize("dia", [23, 24, 25, 29])   # lunes (solo cabe hoy), martes, miércoles y domingo
def test_completa_la_semana_actual_con_corridas_hasta_hoy(web_ctx, historial, dia):
    _, cl = admin_listo(web_ctx)
    web_ctx.app.state.reloj = lambda: HOY.replace(day=dia)
    u, suyo = cuenta_nueva(web_ctx, cl)
    assert "no tiene plan" in accion(cl, "semana", u).text
    accion(cl, "llenar", u, historial=historial, **TODAS)
    r = accion(cl, "semana", u)
    assert "la semana quedó completa" in r.text, r.text[r.text.find("prueba"):][:400]
    d, hechas, total, semana = _hechas(suyo)
    assert hechas == total > 0
    assert all(e["fecha"] <= HOY.replace(day=dia).date().isoformat() for e in semana["sesiones"])
    assert f"semana:{semana['inicio']}" in [x["id"] for x in d["celebraciones"]["hoy"]]
    assert "ya completó la semana" in accion(cl, "semana", u).text


def test_completa_la_semana_pasada_y_los_errores(web_ctx):
    _, cl = admin_listo(web_ctx)
    web_ctx.app.state.reloj = lambda: HOY
    u, suyo = cuenta_nueva(web_ctx, cl)
    assert "no tiene plan" in accion(cl, "semana_pasada", u).text
    accion(cl, "llenar", u, historial="constante", **TODAS)
    assert "ya tenía completa la semana pasada" in accion(cl, "semana_pasada", u).text   # llenar deja cumplidas las pasadas
    web_ctx.app.state.reloj = lambda: HOY.replace(day=4)   # semana 1: la pasada es anterior al plan
    assert "no está en su plan" in accion(cl, "semana_pasada", u).text


def test_completa_la_semana_pasada_cuando_le_faltaban(web_ctx):
    _, cl = admin_listo(web_ctx)
    web_ctx.app.state.reloj = lambda: HOY   # semana 4 del plan
    u, suyo = cuenta_nueva(web_ctx, cl)
    accion(cl, "llenar", u, historial="constante", **TODAS)
    # sin ninguna corrida del plan: la semana pasada (3) queda vacía
    with web_ctx.sesiones() as db:
        db.execute(sa.delete(DatoGarmin).where(DatoGarmin.usuario_id == u.id, DatoGarmin.tipo == "activities"))
        db.commit()
    assert "ya completó" not in accion(cl, "semana_pasada", u).text
    d, hechas, total, _ = _hechas(suyo, -1)
    assert hechas == total > 0
    assert [x["pasada"] for x in d["celebraciones"]["hoy"] if x["tipo"] == "semana"] == [True]


@pytest.mark.parametrize("tipo, esperado", [("grasa", "grasa"), ("musculo", "musculo"), ("ambas", "ambas"), ("prime", "prime"), ("sin_mejora", None)])
def test_nuevo_inbody_de_prueba_deja_la_celebracion_de_cuerpo(web_ctx, tipo, esperado):
    _, cl = admin_listo(web_ctx)
    u, suyo = cuenta_nueva(web_ctx, cl)
    assert "no tiene mediciones" in accion(cl, "inbody", u, tipo=tipo).text
    accion(cl, "llenar", u, historial="constante", **TODAS)
    antes = suyo.get("/data.json").json()["celebraciones"]["cuerpo"]
    assert antes["tipo"] is None   # la última de las tres de prueba retrocede: no celebra por sí sola
    assert "se agregó la medición" in accion(cl, "inbody", u, tipo=tipo).text
    cuerpo = suyo.get("/data.json").json()["celebraciones"]["cuerpo"]
    assert cuerpo["tipo"] == esperado and cuerpo["fecha"] > antes["fecha"] and cuerpo["id"] == f"inbody:{cuerpo['fecha']}"
    assert accion(cl, "inbody", u, tipo="otra").status_code == 422


def test_record_de_prueba_deja_un_record_de_hoy(web_ctx):
    _, cl = admin_listo(web_ctx)
    u, suyo = cuenta_nueva(web_ctx, cl)
    assert "no tiene corridas" in accion(cl, "record", u).text
    accion(cl, "llenar", u, historial="constante", **TODAS)
    assert [x for x in suyo.get("/data.json").json()["celebraciones"]["hoy"] if x["tipo"] == "record"] == []
    assert "su km más rápido" in accion(cl, "record", u).text
    hoy = [x for x in suyo.get("/data.json").json()["celebraciones"]["hoy"] if x["tipo"] == "record"]
    assert [(x["id"], x["antes_s"], x["ahora_s"]) for x in hoy] == [(f"record:1000:{HOY.date().isoformat()}", 330, 318)]


def test_carrera_de_prueba_deja_una_carrera_de_hoy(web_ctx):
    _, cl = admin_listo(web_ctx)
    u, suyo = cuenta_nueva(web_ctx, cl)
    assert "no tiene corridas" in accion(cl, "carrera", u).text
    accion(cl, "llenar", u, historial="constante", **TODAS)
    assert "carrera de 5 km" in accion(cl, "carrera", u).text
    hoy = [x for x in suyo.get("/data.json").json()["celebraciones"]["hoy"] if x["tipo"] == "carrera"]
    assert [(x["id"], x["km"]) for x in hoy] == [(f"carrera:{HOY.date().isoformat()}:0", 5.0)]


@pytest.mark.parametrize("dia", [23, 25, 29])
def test_termina_el_plan_de_prueba_deja_el_plan_terminado_en_hoy(web_ctx, dia):
    _, cl = admin_listo(web_ctx)
    web_ctx.app.state.reloj = lambda: HOY.replace(day=dia)
    u, suyo = cuenta_nueva(web_ctx, cl)
    assert "no tiene plan" in accion(cl, "termina_plan", u).text
    accion(cl, "llenar", u, historial="constante", **TODAS)
    assert not [x for x in suyo.get("/data.json").json()["celebraciones"]["hoy"] if x["tipo"] == "plan"]
    r = accion(cl, "termina_plan", u)
    assert "última semana" in r.text, r.text[r.text.find("prueba"):][:400]
    d = suyo.get("/data.json").json()
    plan = [x for x in d["celebraciones"]["hoy"] if x["tipo"] == "plan"]
    assert len(plan) == 1 and plan[0]["hechas"] == plan[0]["total"] > 0 and d["celebraciones"]["hoy"][0]["tipo"] == "plan"
