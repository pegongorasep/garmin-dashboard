"""Notification preferences: «grupo» split in two, categories that do not apply are hidden, «pausar avisos 7 días»."""
from datetime import timedelta

import sqlalchemy as sa
from alembic import command
from alembic.config import Config

from ayudas import sesion_grupos
from test_web_notificaciones_n4 import suscribir
from web import avisos, push
from web.modelos import Coach, NotificacionApagada, Usuario, ahora


def uid(ctx, correo="a@x.com"):
    with ctx.sesiones() as db:
        return db.query(Usuario).filter_by(correo=correo).one().id


def csrf(cl):
    from ayudas import csrf_de
    return csrf_de(cl.get("/notificaciones").text)


# --- 8a: two group preferences ---

def test_grupo_tiene_dos_preferencias_y_ambas_prendidas_por_defecto(web_ctx):
    assert "grupo" in push.TIPOS and "grupo_hitos" in push.TIPOS
    cl = sesion_grupos(web_ctx, "a@x.com")
    html = cl.get("/notificaciones").text
    assert 'name="grupo"' in html and 'name="grupo_hitos"' in html
    cl.post("/notificaciones/tipos", data={"csrf": csrf(cl), "grupo": "1"})
    with web_ctx.sesiones() as db:
        assert {n.tipo for n in db.query(NotificacionApagada)} >= {"grupo_hitos"} and "grupo" not in {n.tipo for n in db.query(NotificacionApagada)}


def test_los_hitos_usan_su_propio_tipo(web_ctx):
    import inspect
    assert 'push.Aviso(u, "grupo_hitos"' in inspect.getsource(avisos.ciudades) and 'push.Aviso(u, "grupo",' in inspect.getsource(avisos.actividad_grupo)


def test_migracion_0080_quien_apago_grupo_apaga_tambien_los_hitos(tmp_path):
    from web import aprende
    raiz = aprende.ROOT
    eng = sa.create_engine(f"sqlite:///{tmp_path / 'm.db'}")
    cfg = Config(str(raiz / "web" / "alembic.ini"))
    cfg.set_main_option("script_location", str(raiz / "web" / "alembic"))
    with eng.begin() as con:
        cfg.attributes["connection"] = con
        command.upgrade(cfg, "0079")
        con.execute(sa.text("INSERT INTO usuarios (id, correo, es_admin, creado, sensor, sin_plan) VALUES (1, 'a@x.com', 0, '2026-01-01', 'banda', 0), "
                            "(2, 'b@x.com', 0, '2026-01-01', 'banda', 0)"))
        con.execute(sa.text("INSERT INTO notificaciones_apagadas (usuario_id, tipo) VALUES (1, 'grupo'), (2, 'social')"))
        command.upgrade(cfg, "0080")
        filas = set(con.execute(sa.text("SELECT usuario_id, tipo FROM notificaciones_apagadas")).all())
        assert filas == {(1, "grupo"), (1, "grupo_hitos"), (2, "social")}
        assert "notificaciones_pausa_hasta" in {c["name"] for c in sa.inspect(con).get_columns("usuarios")}
        command.downgrade(cfg, "0079")
        assert set(con.execute(sa.text("SELECT usuario_id, tipo FROM notificaciones_apagadas")).all()) == {(1, "grupo"), (2, "social")}


# --- 8b: hide what does not apply ---

def test_sin_tubo_ni_coach_no_salen_corrida_ni_coach(web_ctx):
    cl = sesion_grupos(web_ctx, "a@x.com")
    html = cl.get("/notificaciones").text
    assert 'name="corrida"' not in html and 'name="coach"' not in html and 'name="social"' in html


def test_con_tubo_o_coach_si_salen(web_ctx):
    cl = sesion_grupos(web_ctx, "a@x.com")
    sesion_grupos(web_ctx, "b@x.com")
    with web_ctx.sesiones() as db:
        db.query(Usuario).filter_by(correo="a@x.com").one().repo = "ana/garmin"
        db.add(Coach(atleta_id=uid(web_ctx), coach_id=uid(web_ctx, "b@x.com")))
        db.commit()
    html = cl.get("/notificaciones").text
    assert 'name="corrida"' in html and 'name="coach"' in html


def test_guardar_no_apaga_lo_que_no_se_veia(web_ctx):
    cl = sesion_grupos(web_ctx, "a@x.com")
    cl.post("/notificaciones/tipos", data={"csrf": csrf(cl), "social": "1"})
    with web_ctx.sesiones() as db:
        apagadas = {n.tipo for n in db.query(NotificacionApagada)}
    assert "corrida" not in apagadas and "coach" not in apagadas and "domingo" in apagadas   # hidden: untouched; shown and unchecked: off


# --- 8c: pause 7 days ---

def test_pausar_siete_dias_y_reanudar(web_ctx):
    cl = sesion_grupos(web_ctx, "a@x.com")
    r = cl.post("/notificaciones/pausa", data={"csrf": csrf(cl), "accion": "pausar"})
    assert r.status_code == 303
    with web_ctx.sesiones() as db:
        hasta = db.get(Usuario, uid(web_ctx)).notificaciones_pausa_hasta
    assert timedelta(days=6, hours=23) < hasta - ahora() <= timedelta(days=7)
    html = cl.get("/notificaciones").text
    assert "En pausa hasta el " in html and "Reanudar" in html
    cl.post("/notificaciones/pausa", data={"csrf": csrf(cl), "accion": "reanudar"})
    with web_ctx.sesiones() as db:
        assert db.get(Usuario, uid(web_ctx)).notificaciones_pausa_hasta is None
    assert "En pausa hasta" not in cl.get("/notificaciones").text


def test_estado_de_pausa_sigue_el_idioma_de_la_pagina(web_ctx):
    cl = sesion_grupos(web_ctx, "a@x.com")
    cl.post("/notificaciones/pausa", data={"csrf": csrf(cl), "accion": "pausar"})
    with web_ctx.sesiones() as db:   # an account with no saved language (an old one): the page language (cookie) decides
        db.get(Usuario, uid(web_ctx)).idioma = None
        db.commit()
    web_ctx.app.state.memoria_idioma.olvidar_persona(uid(web_ctx))
    cl.cookies.set("idioma", "en")
    html = cl.get("/notificaciones").text
    assert "Paused until " in html and "En pausa hasta" not in html


def test_en_pausa_no_sale_ningun_push_ni_se_revisa(web_ctx):
    sesion_grupos(web_ctx, "a@x.com")
    u = uid(web_ctx)
    suscribir(web_ctx, u)
    with web_ctx.sesiones() as db:
        usuario = db.get(Usuario, u)
        assert avisos._con_push(db, "semana") == [u]
        assert push.puede_recibir(db, usuario, "social")
        usuario.notificaciones_pausa_hasta = ahora() + timedelta(days=3)
        db.commit()
        assert avisos._con_push(db, "semana") == [] and avisos._con_push(db, "domingo") == []
        assert not push.puede_recibir(db, usuario, "social") and not push.puede_recibir(db, usuario, "chat")
        n = push.notificar(db, web_ctx.settings, usuario, "social", lambda i: ("t", "x"), "/", "t", mandar=web_ctx.app.state.mandar_push)
        assert n == 0 and web_ctx.push_enviados == []
        usuario.notificaciones_pausa_hasta = ahora() - timedelta(minutes=1)   # it ended: back to normal
        db.commit()
        assert avisos._con_push(db, "semana") == [u] and push.puede_recibir(db, usuario, "social")


def test_sessions_reminder_only_for_people_with_a_plan(web_ctx):
    from web.modelos import Ajustes
    cl = sesion_grupos(web_ctx, "a@x.com")
    assert 'name="semana"' not in cl.get("/notificaciones").text   # no plan: nothing to remind
    with web_ctx.sesiones() as db:
        db.add(Ajustes(usuario_id=uid(web_ctx), config={}))
        db.commit()
    assert 'name="semana"' in cl.get("/notificaciones").text


def test_saved_notice_of_the_types_sits_next_to_its_button_in_a_reserved_slot(web_ctx):
    """Sim6 B4: «Guardado.» was at the top of the page, far from the Guardar button of the types card."""
    cl = sesion_grupos(web_ctx, "a@x.com")
    r = cl.post("/notificaciones/tipos", data={"csrf": csrf(cl), "grupo": "1"})
    assert r.headers["location"] == "/notificaciones?ok=tipos#notif-tipos"
    antes = cl.get("/notificaciones").text
    despues = cl.get("/notificaciones?ok=tipos").text
    forma = lambda html: html.split('action="/notificaciones/tipos"')[1].split("</form>")[0]   # noqa: E731
    assert 'class="notif-guardado"' in forma(antes) and "Guardado." not in forma(antes)   # the slot exists before saving: no height change
    assert "Guardado." in forma(despues) and despues.count("Guardado.") == 1
