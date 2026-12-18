"""S2a: `ui.sencillo` (qué viajes salen y en qué orden), `data-letra` y `data-modo` en el HTML."""
from datetime import date

import sqlalchemy as sa

from dashboard import validar
from web import viaje_grupo, viaje_sencillo
from web.modelos import Coach, Grupo, MiembroGrupo, Usuario
from ayudas import csrf_de, listo, post
from test_web_viaje_grupo import Mundo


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
        return viaje_sencillo.armar(db, u, date(2026, 11, dia), viaje, de_grupo)


def mundo(web_ctx):
    m = Mundo(web_ctx)   # «Los Fieras»: Ana (admin), Beto y Carla
    for n in ("Dora", "Eva"):
        persona(m, n)
    return m


def test_varios_grupos_en_su_orden(web_ctx, regla_vieja):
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
    assert r == {"viajes": [
        {"tipo": "grupo", "grupo_id": g2, "estado": "en_camino", "admin": True},
        {"tipo": "grupo", "grupo_id": m.gid, "estado": "en_camino", "admin": True},
        {"tipo": "grupo", "grupo_id": g6, "estado": "llego", "admin": True},
        {"tipo": "grupo", "grupo_id": g4, "estado": "sin_ruta", "admin": False},
        {"tipo": "grupo", "grupo_id": g3, "estado": "sin_ruta", "admin": True}], "puede_empezar": True}
    assert g5 not in [v.get("grupo_id") for v in r["viajes"]]   # en pausa: no sale
    assert validar.problemas({"ui": {"sencillo": r}}) == [] or "ui.sencillo" not in " ".join(validar.problemas({"ui": {"sencillo": r}}))


def test_grupo_sin_ruta_tras_abandonar(web_ctx, regla_vieja):
    m = mundo(web_ctx)
    m.elegir("progreso")
    cl = m.cl["Ana"]
    assert cl.post(f"/api/grupos/{m.gid}/viaje/abandonar", data={"csrf": csrf_de(cl.get("/grupos/nuevo").text), "ruta": "progreso"}).status_code == 200
    assert sencillo(m)["viajes"] == [{"tipo": "grupo", "grupo_id": m.gid, "estado": "sin_ruta", "admin": True}]
    assert sencillo(m, "Beto")["viajes"] == [{"tipo": "grupo", "grupo_id": m.gid, "estado": "sin_ruta", "admin": False}]


def test_viaje_personal_ordena_y_decide_puede_empezar(web_ctx, regla_vieja):
    m = mundo(web_ctx)
    g2 = grupo(m, "Alfa", "Ana", "Dora")
    m.elegir("progreso", gid=g2)
    m.corre("Dora", 23, 3.0)
    en = sencillo(m, viaje={"estado": "en_camino"})
    assert en["puede_empezar"] is False
    assert en["viajes"] == [{"tipo": "grupo", "grupo_id": g2, "estado": "en_camino", "admin": True},
                            {"tipo": "personal", "estado": "en_camino"}, {"tipo": "grupo", "grupo_id": m.gid, "estado": "sin_ruta", "admin": True}]
    m.corre("Ana", 24, 2.0)   # su caminata personal es la más reciente: sube al primer lugar
    assert sencillo(m, viaje={"estado": "en_camino"})["viajes"][0] == {"tipo": "personal", "estado": "en_camino"}
    llego = sencillo(m, viaje={"estado": "llego"})
    assert llego["puede_empezar"] is True and llego["viajes"][1] == {"tipo": "personal", "estado": "llego"}
    for raro in (None, {"estado": "invitar", "ocultar": "/x"}):   # invitar o nada: no hay viaje personal
        r = sencillo(m, viaje=raro)
        assert r["puede_empezar"] is True and all(v["tipo"] == "grupo" for v in r["viajes"])


def test_sin_grupos(web_ctx):
    m = mundo(web_ctx)
    assert sencillo(m, "Dora") == {"viajes": [], "puede_empezar": True}


def test_pocas_consultas_no_por_grupo(web_ctx, regla_vieja):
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
                viaje_sencillo.armar(db, u, date(2026, 11, 24), None, de_grupo)
            finally:
                sa.event.remove(db.get_bind(), "before_cursor_execute", cuenta)
        cuentas.append(len(n))
    assert cuentas[0] == cuentas[1] <= 4   # nada por grupo ni por miembro


def test_data_json_solo_en_sencillo_y_propio(web_ctx, regla_vieja):
    uid, cl = listo(web_ctx, "a@x.com")
    assert "sencillo" not in cl.get("/data.json").json()["ui"]   # completo
    post(cl, "/modo", uso="sencillo")
    datos = cl.get("/data.json").json()
    assert datos["ui"]["sencillo"] == {"viajes": [], "puede_empezar": True} and validar.problemas(datos) == []
    with web_ctx.sesiones() as db:
        g = Grupo(nombre="Los Fieras")
        db.add(g)
        db.flush()
        db.add(MiembroGrupo(grupo_id=g.id, usuario_id=uid, rol="miembro"))
        db.commit()
        gid = g.id
    assert cl.get("/data.json").json()["ui"]["sencillo"]["viajes"] == [{"tipo": "grupo", "grupo_id": gid, "estado": "sin_ruta", "admin": False}]
    uid_c, coach = listo(web_ctx, "c@x.com", con_plan=False)
    with web_ctx.sesiones() as db:
        db.add(Coach(atleta_id=uid, coach_id=uid_c))
        db.commit()
    assert "sencillo" not in coach.get(f"/a/{uid}/data.json").json()["ui"]


def test_letra_y_modo_en_el_html(web_ctx, regla_vieja):
    uid, cl = listo(web_ctx)
    inicio = cl.get("/").text
    assert "data-letra" not in inicio and "data-modo" not in inicio   # completo
    post(cl, "/modo", uso="sencillo")
    inicio = cl.get("/").text
    assert 'data-modo="sencillo"' in inicio and "data-letra" not in inicio   # letra normal
    post(cl, "/letra", letra="grande")
    assert '<html lang="es" data-letra="grande">' in cl.get("/").text and 'data-modo="sencillo"' in cl.get("/").text
    assert 'data-letra="grande"' in cl.get("/modo").text   # páginas Jinja
    post(cl, "/letra", letra="muy_grande")
    assert 'data-letra="muy_grande"' in cl.get("/letra").text
    post(cl, "/modo", uso="completo")   # en completo no se aplica nunca, aunque la cuenta guarde la letra
    assert "data-letra" not in cl.get("/").text and "data-letra" not in cl.get("/letra").text


def test_validar_acepta_y_rechaza():
    def ok(x):
        return not any("sencillo" in p for p in validar.problemas({"ui": {"sencillo": x}}))
    bueno = {"viajes": [{"tipo": "grupo", "grupo_id": 3, "estado": "sin_ruta", "admin": False}, {"tipo": "personal", "estado": "llego"}],
             "puede_empezar": True}
    assert ok(bueno) and ok({"viajes": [], "puede_empezar": False})
    for malo in ([], {"viajes": []}, {**bueno, "extra": 1}, {**bueno, "puede_empezar": 1},
                 {**bueno, "viajes": [{"tipo": "grupo", "grupo_id": 3, "estado": "sin_ruta", "admin": False, "nombre": "Ana"}]},
                 {**bueno, "viajes": [{"tipo": "grupo", "grupo_id": "3", "estado": "sin_ruta", "admin": False}]},
                 {**bueno, "viajes": [{"tipo": "grupo", "grupo_id": 3, "estado": "invitar", "admin": False}]},
                 {**bueno, "viajes": [{"tipo": "personal", "estado": "sin_ruta"}]},
                 {**bueno, "viajes": [{"tipo": "otro", "estado": "llego"}]}):
        assert not ok(malo), malo
