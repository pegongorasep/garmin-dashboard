"""Primer inicio (ui.primer_inicio): las barras de los primeros pasos, «+ Registrar actividad» y la lista del coach."""
import copy
import json
from datetime import date

from dashboard import validar
from web import primer_inicio
from web.modelos import ActividadManual, DatoGarmin, SourceDiagnostic, Ajustes, Consentimiento, InBody, Grupo, MiembroGrupo, Usuario
from web.privacidad import VERSION_AVISO
from ayudas import CONFIG, crear_usuario, dar, entrar, listo


def nuevo(ctx, correo="n@x.com"):
    uid = crear_usuario(ctx, correo)
    with ctx.sesiones() as db:
        db.add(Consentimiento(usuario_id=uid, version_aviso=VERSION_AVISO))
        db.commit()
    return uid, entrar(ctx, ctx.cliente(), correo)


def pi(cl, url="/data.json"):
    d = cl.get(url).json()
    assert validar.problemas(d) == []
    return d["ui"]["primer_inicio"]


def test_cuenta_nueva_registra_primera_corrida_desde_hoy(web_ctx):
    from ayudas import datos, enviar

    _, cl = nuevo(web_ctx)
    antes = cl.get("/data.json").json()
    assert antes["datos_al"] is None
    assert antes["hoy"]["tarjeta"]["tipo"] != "primera_sync"
    assert antes["semana_libre"]["actividades"] == 0
    registrar = antes["ui"]["primer_inicio"]["registrar"]
    respuesta = enviar(cl, registrar, datos(fecha=antes["generado"][:10]))
    assert respuesta.status_code == 303 and respuesta.headers["location"] == "/#hoy"
    despues = cl.get("/data.json").json()
    assert despues["datos_al"] is None
    assert despues["semana_libre"]["actividades"] == 1
    assert despues["semana_libre"]["minutos"] == 30
    assert antes["ui"]["primer_inicio"]["sin_actividad"] is True and despues["ui"]["primer_inicio"]["sin_actividad"] is False


def con_tubo(ctx, uid):
    """An account in the old tube flow (GitHub App installed, no repo yet). The tube is deprecated: same steps as everybody."""
    cambiar(ctx, uid, gh_instalacion=7)


def barras(cl):
    return pi(cl)["barras"]


def saltar(cl, aviso):
    token = cl.get("/").text.split('data-csrf="')[1].split('"')[0]
    assert cl.post("/avisos/ocultar", data={"id": aviso, "huella": "0", "csrf": token}).json() == {"ok": True}


def cambiar(ctx, uid, **campos):
    with ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        for k, v in campos.items():
            setattr(u, k, v)
        db.commit()


def poner_plan(ctx, uid):
    with ctx.sesiones() as db:
        db.add(Ajustes(usuario_id=uid, config=copy.deepcopy(CONFIG)))
        db.commit()


def poner_grupo(ctx, uid):
    with ctx.sesiones() as db:
        g = Grupo(nombre="G", creado_por=uid)
        db.add(g)
        db.commit()
        db.add(MiembroGrupo(grupo_id=g.id, usuario_id=uid))
        db.commit()


def poner_inbody(ctx, uid):
    with ctx.sesiones() as db:
        db.add(InBody(usuario_id=uid, fecha="2026-11-20", valores={"fecha": "2026-11-20", "peso_kg": 80.0}))
        db.commit()


def resumen(b):
    return b["vista"], b["hechos"], b["siguiente"], b["lista"]


def test_con_plan_cinco_pasos_y_el_reloj_primero_nunca_garmin(web_ctx):
    uid, cl = nuevo(web_ctx)
    con_tubo(web_ctx, uid)
    b = barras(cl)
    assert resumen(b) == ("reloj", 0, "reloj", ["viaje", "notif"])   # no running plan: the three steps of everybody
    assert [p["id"] for p in b["pasos"]] == ["reloj", "viaje", "notif"]
    poner_plan(web_ctx, uid)   # with a running plan: the five
    b = barras(cl)
    assert resumen(b) == ("reloj", 2, "reloj", ["grupo", "inbody"])
    assert b["llave"] == uid and b["liga"] is None and b["ocultar"] == "/avisos/ocultar"
    assert b["pasos"] == [{"id": "cuenta", "hecho": True, "url": None, "saltar": None},
                          {"id": "reloj", "hecho": False, "url": None, "saltar": "paso_reloj"},
                          {"id": "plan", "hecho": True, "url": "/plan/nuevo", "saltar": "paso_plan"},
                          {"id": "grupo", "hecho": False, "url": "/grupos", "saltar": "paso_grupo"},
                          {"id": "inbody", "hecho": False, "url": "/cuerpo", "saltar": "paso_inbody"}]
    assert "pasos" not in pi(cl) and "garmin" not in pi(cl)
    assert "/bienvenida" not in json.dumps(cl.get("/data.json").json()["ui"])


def test_saltar_cada_uno_en_orden_hasta_cinco(web_ctx):
    uid, cl = nuevo(web_ctx)
    con_tubo(web_ctx, uid)
    token = cl.get("/").text.split('data-csrf="')[1].split('"')[0]
    assert cl.post("/avisos/ocultar", data={"id": "paso_reloj", "huella": "0"}).status_code == 403   # sin CSRF
    poner_plan(web_ctx, uid)   # the five steps are for who has a running plan
    assert barras(cl)["hechos"] == 2 and token
    vistos = []
    for aviso in ("paso_reloj", "paso_grupo", "paso_inbody"):
        saltar(cl, aviso)
        vistos.append(resumen(barras(cl)))
    assert vistos == [("compacta", 3, "grupo", []), ("compacta", 4, "inbody", []), ("completa", 5, None, [])]
    assert all(p["hecho"] for p in barras(cl)["pasos"])


def test_el_siguiente_es_el_primero_pendiente_y_cada_paso_se_cumple(web_ctx):
    uid, cl = nuevo(web_ctx)
    con_tubo(web_ctx, uid)
    poner_inbody(web_ctx, uid)
    poner_plan(web_ctx, uid)
    assert resumen(barras(cl)) == ("reloj", 3, "reloj", ["grupo"])
    cambiar(web_ctx, uid, repo_id=5)   # the copy connected does not fulfil the phone step
    assert resumen(barras(cl)) == ("reloj", 3, "reloj", ["grupo"])
    with web_ctx.sesiones() as db:   # data from the phone does, tube or not
        db.add(SourceDiagnostic(usuario_id=uid, fuente="hc", datos={"permisos": 3}))
        db.commit()
    assert resumen(barras(cl)) == ("compacta", 4, "grupo", [])
    poner_grupo(web_ctx, uid)
    assert resumen(barras(cl)) == ("completa", 5, None, [])
    assert pi(cl)["registrar"] == "/actividad/nueva"   # registrar no se va nunca


def test_mientras_llega_el_historial_el_plan_espera(web_ctx):
    uid, cl = nuevo(web_ctx)
    cambiar(web_ctx, uid, repo_id=5, historial_pendiente=True)
    assert resumen(barras(cl)) == ("historial", 1, None, ["reloj", "grupo", "inbody"])
    cambiar(web_ctx, uid, historial_pendiente=False)   # fuera de la caché: se ve al momento
    assert resumen(barras(cl)) == ("reloj", 0, "reloj", ["viaje", "notif"])   # no plan arrived: the three steps


def test_cuenta_que_ya_existia_con_pendientes_ve_la_compacta(web_ctx):
    uid, cl = listo(web_ctx, "vieja@x.com")
    cambiar(web_ctx, uid, repo_id=9)
    assert resumen(barras(cl)) == ("reloj", 2, "reloj", ["grupo", "inbody"])   # had the tube and a plan: now the phone step
    saltar(cl, "paso_reloj")
    assert resumen(barras(cl)) == ("compacta", 3, "grupo", [])
    assert pi(cl)["sin_actividad"] is True
    poner_grupo(web_ctx, uid)
    poner_inbody(web_ctx, uid)
    assert barras(cl)["vista"] == "completa"


def test_reloj_saltado_y_luego_conectado_vuelve_a_esperar_si_faltan_pasos(web_ctx):
    uid, cl = nuevo(web_ctx)
    con_tubo(web_ctx, uid)
    saltar(cl, "paso_reloj")
    assert barras(cl)["vista"] == "compacta"
    cambiar(web_ctx, uid, repo_id=5, historial_pendiente=True)
    assert resumen(barras(cl))[:2] == ("historial", 2)   # a plan is being built: the five steps, the watch one skipped


def test_coach_ve_la_lista_sin_barras(web_ctx):
    uid_a, atleta = listo(web_ctx, "atleta@x.com")
    _, coach = listo(web_ctx, "coach@x.com", con_plan=False)
    dar(atleta, "coach@x.com")
    saltar(atleta, "paso_inbody")   # saltar es de la tarjeta del atleta: al coach le sigue saliendo lo que falta
    assert pi(coach, f"/a/{uid_a}/data.json") == {"registrar": f"/a/{uid_a}/actividad/nueva", "discreto": False, "con_fuente": True,
                                                  "pasos": [{"id": "inbody", "url": f"/a/{uid_a}/cuerpo"}]}
    with web_ctx.sesiones() as db:
        assert primer_inicio.de(db, db.get(Usuario, uid_a), f"/a/{uid_a}", editable=False) == {"registrar": None, "discreto": False, "con_fuente": True, "pasos": []}


def test_ajustes_con_app_instalada_sin_copia_muestra_la_seccion_retirada(web_ctx):
    uid, cl = nuevo(web_ctx)
    con_tubo(web_ctx, uid)
    saltar(cl, "paso_reloj")
    html = cl.get("/ajustes").text
    assert "ya no se usa" in html and 'href="/bienvenida"' not in html and "Conectar Garmin" not in html


def test_guia_activa_ya_no_exige_sin_ajustes():
    from types import SimpleNamespace as S
    from web.onboarding import guia_activa
    e = {"consentimiento": True, "datos": False, "vinculado": False, "ajustes": True}
    assert guia_activa(S(app_github=True), S(gh_instalacion=None), e)


def test_discreto_es_si_la_persona_tiene_garmin(web_ctx):
    uid, cl = nuevo(web_ctx)
    assert pi(cl)["discreto"] is False
    with web_ctx.sesiones() as db:
        db.get(Usuario, uid).repo_id = 123
        db.commit()
    assert pi(cl)["discreto"] is True


# --- F4c: people without the tube see «Conecta tu reloj» instead of the Garmin step

def test_sin_tubo_el_primer_paso_es_el_reloj(web_ctx):
    uid, cl = nuevo(web_ctx)
    b = barras(cl)
    assert resumen(b) == ("reloj", 0, "reloj", ["viaje", "notif"])
    assert [p["id"] for p in b["pasos"]] == ["reloj", "viaje", "notif"]
    assert {"id": "reloj", "hecho": False, "url": None, "saltar": "paso_reloj"} in b["pasos"]
    assert "/bienvenida" not in json.dumps(cl.get("/data.json").json()["ui"])   # nowhere in Hoy (bars, empty states)
    assert b["meses"] is None


def test_sin_tubo_se_cumple_con_datos_del_telefono_o_se_salta(web_ctx):
    uid, cl = nuevo(web_ctx)
    with web_ctx.sesiones() as db:
        db.add(SourceDiagnostic(usuario_id=uid, fuente="hc", datos={"permisos": 3}))
        db.commit()
    assert resumen(barras(cl)) == ("compacta", 1, "viaje", [])
    with web_ctx.sesiones() as db:
        db.query(SourceDiagnostic).delete()
        db.commit()
    assert barras(cl)["vista"] == "reloj"
    with web_ctx.sesiones() as db:
        db.add(ActividadManual(usuario_id=uid, origen="apple", source_id="x1", fecha=date(2026, 11, 20), tipo="correr", duracion_s=1800))
        db.commit()
    assert resumen(barras(cl))[:2] == ("compacta", 1)
    uid2, cl2 = nuevo(web_ctx, "otro@x.com")
    saltar(cl2, "paso_reloj")
    assert resumen(barras(cl2)) == ("compacta", 1, "viaje", [])   # «No tengo reloj»: a walker, three steps


def test_quien_tiene_o_tuvo_el_tubo_recibe_el_paso_del_reloj(web_ctx):
    uid, cl = nuevo(web_ctx)
    cambiar(web_ctx, uid, repo_id=5)
    assert resumen(barras(cl))[:3] == ("reloj", 0, "reloj")
    assert all(p["id"] != "garmin" for p in barras(cl)["pasos"])
    uid2, cl2 = nuevo(web_ctx, "viejo@x.com")
    with web_ctx.sesiones() as db:   # connected Garmin before (data in the base), tube since dropped
        db.add(DatoGarmin(usuario_id=uid2, tipo="dia", clave="2026-11-24", contenido={"calendarDate": "2026-11-24"}))
        db.commit()
    assert resumen(barras(cl2))[:3] == ("reloj", 0, "reloj")


def test_ajustes_solo_muestra_garmin_a_quien_sigue_conectado(web_ctx):
    uid, cl = nuevo(web_ctx)
    poner_plan(web_ctx, uid)

    def seccion():
        html = cl.get("/ajustes").text
        assert 'href="/bienvenida"' not in html and "Conectar Garmin" not in html
        return "garmin-caja" in html

    assert not seccion()
    with web_ctx.sesiones() as db:   # only old data left, no connection
        db.add(DatoGarmin(usuario_id=uid, tipo="dia", clave="2026-11-24", contenido={"calendarDate": "2026-11-24"}))
        db.commit()
    assert not seccion()
    con_tubo(web_ctx, uid)
    assert seccion()
    cambiar(web_ctx, uid, gh_instalacion=None, repo_id=5)
    assert seccion() and "Desconectar Garmin" in cl.get("/ajustes").text


def test_sin_tubo_no_hay_barra_de_sincronizacion(web_ctx):
    uid, cl = nuevo(web_ctx)
    assert cl.get("/api/sync").json() == {"sinc": None}
    sy = cl.get("/data.json").json()["ui"]["sync"]
    assert not sy["puede"] and sy["url_autorizar"] is None   # the inert default: no sync button, no authorize prompt


def test_who_walks_gets_three_steps_and_the_checklist_completes_without_a_plan(web_ctx):
    uid, cl = nuevo(web_ctx)
    b = barras(cl)
    assert b["total"] == 3 and len(b["pasos"]) == 3   # nobody has said anything yet: no running plan, the three steps
    saltar(cl, "paso_reloj")   # «No tengo reloj»
    b = barras(cl)
    assert b["total"] == 3 and [p["id"] for p in b["pasos"]] == ["reloj", "viaje", "notif"] and "plan" not in json.dumps(b["pasos"])
    assert resumen(b) == ("compacta", 1, "viaje", [])
    saltar(cl, "paso_viaje")
    with web_ctx.sesiones() as db:
        db.get(Usuario, uid).notificaciones = True   # turned on
        db.commit()
    assert resumen(barras(cl)) == ("completa", 3, None, [])
    # a runner (with a plan) keeps the five
    uid2, cl2 = nuevo(web_ctx, "corre@x.com")
    with web_ctx.sesiones() as db:
        db.add(Ajustes(usuario_id=uid2, config=CONFIG))
        db.commit()
    assert barras(cl2)["total"] == 5


def test_con_fuente_es_tubo_o_telefono_y_el_menu_trae_anotar_a_mano(web_ctx):
    from types import SimpleNamespace as S
    from web import calculo
    solo = S(tubo=False, reloj=False)
    assert primer_inicio.con_fuente(solo) is False
    assert primer_inicio.con_fuente(S(tubo=True, reloj=False)) and primer_inicio.con_fuente(S(tubo=False, reloj=True))
    uid, cl = nuevo(web_ctx)
    assert pi(cl)["con_fuente"] is False   # no watch, no phone: the page offers a small link
    with web_ctx.sesiones() as db:
        db.get(Usuario, uid).repo_id = 123
        db.commit()
    assert pi(cl)["con_fuente"] is True
    urls = [i["url"] for i in calculo.menu_de("es", "viajes")]
    assert "/actividad/nueva" in urls and urls.index("/actividad/nueva") < urls.index("/salir")
    assert [i["texto"] for i in calculo.menu_de("es", "viajes") if i["url"] == "/actividad/nueva"] == ["Anotar a mano"]


def test_watch_card_goes_away_by_itself_after_the_first_week(web_ctx):
    """Sim6 B2 #4: «¿Tienes un reloj inteligente?» (vista reloj, the big card) is only for the first week; later the compact line."""
    from datetime import timedelta
    from web.modelos import ahora
    uid, cl = nuevo(web_ctx)
    assert barras(cl)["vista"] == "reloj"   # day 0: asked
    with web_ctx.sesiones() as db:
        db.get(Usuario, uid).creado = ahora() - timedelta(days=8)
        db.commit()
    b = barras(cl)
    assert b["vista"] != "reloj" and "reloj" not in b["lista"] and b["siguiente"] != "reloj"
    assert next(p for p in b["pasos"] if p["id"] == "reloj")["hecho"] is True
