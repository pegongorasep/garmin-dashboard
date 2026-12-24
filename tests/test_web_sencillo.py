"""S2a: `ui.sencillo` (qué viajes salen y en qué orden), `data-letra` y `data-letra` en el HTML."""
from datetime import date

import sqlalchemy as sa

from dashboard import validar
from web import viaje_grupo, viajes_orden
from web.modelos import Coach, Grupo, MiembroGrupo, Usuario
from ayudas import csrf_de, listo, post
from test_web_viaje_grupo import Mundo, viajes_redondos  # noqa: F401 - autouse fixture: round trips


def grupo(m, nombre, *quienes, admin=None):
    """Otro grupo con esas personas (ya creadas en `m`); `admin` = quién administra (por omisión, la primera)."""
    with m.ctx.sesiones() as db:
        g = Grupo(nombre=nombre)
        db.add(g)
        db.flush()
        db.add_all(MiembroGrupo(grupo_id=g.id, usuario_id=m.ids[q], rol="admin" if q == (admin or quienes[0]) else "miembro") for q in quienes)
        db.commit()
        return g.id


def persona(m, nombre):
    with m.ctx.sesiones() as db:
        m.nuevo(db, nombre, unir=False)
        db.commit()


def sencillo(m, quien="Ana", dia=24, viaje=None):
    with m.ctx.sesiones() as db:
        u = db.get(Usuario, m.ids[quien])
        de_grupo = viaje_grupo.para_hoy(db, u, date(2026, 11, dia), "es")
        r = viajes_orden.armar(db, u, date(2026, 11, dia), viaje, de_grupo)
        # the line of each card is in test_viaje_linea; the headline and `nuevo` are in test_viajes_titular
        return {k: v for k, v in {**r, "viajes": [{k: v for k, v in x.items() if k not in ("linea", "titular")} for x in r["viajes"]]}.items() if k != "nuevo"}


def mundo(web_ctx):
    m = Mundo(web_ctx)   # «Los Fieras»: Ana (admin), Beto y Carla
    for n in ("Dora", "Eva"):
        persona(m, n)
    return m


def test_varios_grupos_en_su_orden(web_ctx):
    m = mundo(web_ctx)
    g2 = grupo(m, "Alfa", "Ana", "Dora")
    g3 = grupo(m, "Zeta", "Ana", "Beto")                  # sin viaje, Ana administra
    g4 = grupo(m, "Beta", "Beto", "Ana", admin="Beto")    # sin viaje, Ana no administra
    g5 = grupo(m, "Pausa", "Ana", "Dora")
    g6 = grupo(m, "Llegaron", "Ana", "Eva")
    m.elegir("progreso")                                   # Los Fieras: Beto corre el 21
    m.corre("Beto", 21, 5.0)
    m.elegir("progreso", gid=g2)                           # Alfa: Dora corre el 23 (más reciente)
    m.corre("Dora", 23, 3.0)
    m.elegir("progreso", gid=g6)                           # Llegaron: Eva completa los 35 km
    m.corre("Eva", 22, 36.0)
    m.elegir("progreso", gid=g5)
    with m.ctx.sesiones() as db:
        db.query(MiembroGrupo).filter_by(grupo_id=g5, usuario_id=m.ids["Ana"]).one().pausado = True
        db.commit()
    r = sencillo(m)
    pausa = [v for v in r["viajes"] if v.get("grupo_id") == g5]   # paused: the tab stays, marked «en pausa» (it must not read as being kicked out)
    assert pausa == [{"tipo": "grupo", "grupo_id": g5, "estado": "sin_ruta", "admin": True, "puede_elegir": False, "pausado": True}]
    r = {**r, "viajes": [v for v in r["viajes"] if v.get("grupo_id") != g5]}
    assert r == {"viajes": [
        {"tipo": "grupo", "grupo_id": g2, "estado": "en_camino", "admin": True, "puede_elegir": True},
        # choosing a route writes a system chat line (today): Alfa, Llegaron and Los Fieras tie on recency and go by name
        {"tipo": "grupo", "grupo_id": g6, "estado": "llego", "admin": True, "puede_elegir": True},
        {"tipo": "grupo", "grupo_id": m.gid, "estado": "en_camino", "admin": True, "puede_elegir": True},
        {"tipo": "grupo", "grupo_id": g4, "estado": "sin_ruta", "admin": False, "puede_elegir": True},   # el estado ya no manda: sin actividad, por nombre (Beta, Zeta)
        {"tipo": "grupo", "grupo_id": g3, "estado": "sin_ruta", "admin": True, "puede_elegir": True},
        {"tipo": "personal", "estado": "sin_ruta"}], "puede_empezar": True}
    assert not any("sencillo" in x for x in validar.problemas({"ui": {"sencillo": {"viajes": pausa, "puede_empezar": True}}}))
    assert validar.problemas({"ui": {"sencillo": r}}) == [] or "ui.sencillo" not in " ".join(validar.problemas({"ui": {"sencillo": r}}))


def test_grupo_sin_ruta_tras_abandonar(web_ctx):
    m = mundo(web_ctx)
    m.elegir("progreso")
    cl = m.cl["Ana"]
    assert cl.post(f"/api/grupos/{m.gid}/viaje/abandonar", data={"csrf": csrf_de(cl.get("/grupos/nuevo").text), "ruta": "progreso"}).status_code == 200
    assert sencillo(m)["viajes"][:1] == [{"tipo": "grupo", "grupo_id": m.gid, "estado": "sin_ruta", "admin": True, "puede_elegir": True}]
    assert sencillo(m, "Beto")["viajes"][:1] == [{"tipo": "grupo", "grupo_id": m.gid, "estado": "sin_ruta", "admin": False, "puede_elegir": True}]


def test_viaje_personal_ordena_y_decide_puede_empezar(web_ctx):
    m = mundo(web_ctx)
    g2 = grupo(m, "Alfa", "Ana", "Dora")
    m.elegir("progreso", gid=g2)
    m.corre("Dora", 23, 3.0)
    en = sencillo(m, viaje={"estado": "en_camino"})
    assert en["puede_empezar"] is False
    assert en["viajes"] == [{"tipo": "grupo", "grupo_id": g2, "estado": "en_camino", "admin": True, "puede_elegir": True},   # Tu viaje va siempre al final (V3)
                            {"tipo": "grupo", "grupo_id": m.gid, "estado": "sin_ruta", "admin": True, "puede_elegir": True}, {"tipo": "personal", "estado": "en_camino"}]
    m.corre("Ana", 24, 2.0)
    assert sencillo(m, viaje={"estado": "en_camino"})["viajes"][-1] == {"tipo": "personal", "estado": "en_camino"}
    llego = sencillo(m, viaje={"estado": "llego"})
    assert llego["puede_empezar"] is True and llego["viajes"][-1] == {"tipo": "personal", "estado": "llego"}
    for raro in (None, {"estado": "invitar", "ocultar": "/x"}):   # invitar o nada: Tu viaje sale igual, sin ruta (siempre al final)
        r = sencillo(m, viaje=raro)
        assert r["puede_empezar"] is True and r["viajes"][-1] == {"tipo": "personal", "estado": "sin_ruta"}
        assert all(v["tipo"] == "grupo" for v in r["viajes"][:-1])


def test_sin_grupos(web_ctx):
    m = mundo(web_ctx)
    assert sencillo(m, "Dora") == {"viajes": [{"tipo": "personal", "estado": "sin_ruta"}], "puede_empezar": True}   # Tu viaje siempre sale


def test_pocas_consultas_no_por_grupo(web_ctx):
    m = mundo(web_ctx)
    m.elegir("progreso")   # con algo en camino (lo que cuesta) y luego tres grupos más
    cuentas = []
    for extra in (0, 3):
        for k in range(extra):
            g = grupo(m, f"G{k}", "Ana", "Dora")
            m.elegir("progreso", gid=g)
        n = []
        cuenta = lambda *a: n.append(1)   # noqa: E731
        with m.ctx.sesiones() as db:
            u = db.get(Usuario, m.ids["Ana"])
            de_grupo = viaje_grupo.para_hoy(db, u, date(2026, 11, 24), "es")
            sa.event.listen(db.get_bind(), "before_cursor_execute", cuenta)
            try:
                viajes_orden.armar(db, u, date(2026, 11, 24), None, de_grupo)
            finally:
                sa.event.remove(db.get_bind(), "before_cursor_execute", cuenta)
        cuentas.append(len(n))
    assert cuentas[0] == cuentas[1] <= 9   # nada por grupo ni por miembro (los 9: grupos, miembros, km, actividades, mensajes)


def test_data_json_trae_sencillo_solo_a_la_propia_persona(web_ctx):
    uid, cl = listo(web_ctx, "a@x.com")
    datos = cl.get("/data.json").json()
    assert datos["ui"]["sencillo"] == {
        "viajes": [{"tipo": "personal", "estado": "sin_ruta", "linea": "Empieza tu viaje",
                    "titular": {"etiqueta": "Tu viaje", "pre": "¿A dónde vamos?", "pre_n": "¿a dónde vamos?"}}],
        "puede_empezar": True, "nuevo": ["empezar", "crear", "unirme"]} and validar.problemas(datos) == []
    with web_ctx.sesiones() as db:
        g = Grupo(nombre="Los Fieras")
        db.add(g)
        db.flush()
        db.add(MiembroGrupo(grupo_id=g.id, usuario_id=uid, rol="miembro"))
        db.commit()
        gid = g.id
    viajes = cl.get("/data.json").json()["ui"]["sencillo"]["viajes"]
    assert [{k: v for k, v in x.items() if k != "titular"} for x in viajes] == [
        {"tipo": "grupo", "grupo_id": gid, "estado": "sin_ruta", "admin": False, "puede_elegir": True, "linea": "Sin ruta aún"},
        {"tipo": "personal", "estado": "sin_ruta", "linea": "Empieza tu viaje"}]
    assert [x["titular"]["pre"] for x in viajes] == ["¿A dónde va el grupo?", "¿A dónde vamos?"]   # a member may choose while there is no route
    uid_c, coach = listo(web_ctx, "c@x.com", con_plan=False)
    with web_ctx.sesiones() as db:
        db.add(Coach(atleta_id=uid, coach_id=uid_c))
        db.commit()
    assert "sencillo" not in coach.get(f"/a/{uid}/data.json").json()["ui"]


def test_letra_en_el_html(web_ctx):
    uid, cl = listo(web_ctx)
    assert "data-letra" not in cl.get("/").text   # letra normal
    post(cl, "/letra", letra="grande")
    assert '<html lang="es" data-letra="grande">' in cl.get("/").text
    assert 'data-letra="grande"' in cl.get("/ajustes").text   # páginas Jinja
    post(cl, "/letra", letra="muy_grande")
    assert 'data-letra="muy_grande"' in cl.get("/letra").text


def test_validar_acepta_y_rechaza():
    def ok(x):
        return not any("sencillo" in p for p in validar.problemas({"ui": {"sencillo": x}}))
    bueno = {"viajes": [{"tipo": "grupo", "grupo_id": 3, "estado": "sin_ruta", "admin": False, "puede_elegir": True}, {"tipo": "personal", "estado": "llego"}],
             "puede_empezar": True}
    assert ok(bueno) and ok({"viajes": [], "puede_empezar": False})
    for malo in ([], {"viajes": []}, {**bueno, "extra": 1}, {**bueno, "puede_empezar": 1},
                 {**bueno, "viajes": [{"tipo": "grupo", "grupo_id": 3, "estado": "sin_ruta", "admin": False, "nombre": "Ana"}]},
                 {**bueno, "viajes": [{"tipo": "grupo", "grupo_id": "3", "estado": "sin_ruta", "admin": False}]},
                 {**bueno, "viajes": [{"tipo": "grupo", "grupo_id": 3, "estado": "invitar", "admin": False}]},
                 {**bueno, "viajes": [{"tipo": "personal", "estado": "invitar"}]},
                 {**bueno, "viajes": [{"tipo": "grupo", "grupo_id": 3, "estado": "sin_ruta", "admin": False, "pausado": False}]},
                 {**bueno, "viajes": [{"tipo": "otro", "estado": "llego"}]}):
        assert not ok(malo), malo


def test_ui_sin_grupo_solo_sin_grupos(web_ctx):
    """`ui.sin_grupo` (the join-or-create card of Tu viaje) is true only with no group."""
    from web import calculo
    m = mundo(web_ctx)
    with m.ctx.sesiones() as db:
        assert calculo.calcular(db, db.get(Usuario, m.ids["Dora"]), viaje=True)["ui"]["sin_grupo"] is True
        assert calculo.calcular(db, db.get(Usuario, m.ids["Ana"]), viaje=True)["ui"]["sin_grupo"] is False

