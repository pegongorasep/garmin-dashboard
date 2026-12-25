"""G2: grupos (crear, unirse, salir, quitar, pausar) y foto para quienes comparten grupo."""
import re

from datetime import datetime

from web import perfil
from web.modelos import Grupo, InvitacionGrupo, MiembroGrupo, Usuario
from ayudas import (
    con_exif_gps,
    crear,
    crear_usuario,
    csrf_de,
    entrar,
    liga,
    post_grupos as post,
    sesion_grupos as sesion,
)


def test_crear_y_unirse(web_ctx):
    a, b = sesion(web_ctx, "a@x.com"), sesion(web_ctx, "b@x.com")
    gid = crear(a)
    assert "Los Fieras" in a.get(f"/grupos/{gid}").text
    tk = liga(a, gid)
    assert b.get(f"/grupos/{gid}").status_code == 404           # aún no es miembro
    assert "Los Fieras" in b.get(f"/grupos/unirse/{tk}").text    # GET no une
    assert b.get(f"/grupos/{gid}").status_code == 404
    assert post(b, f"/grupos/unirse/{tk}").headers["location"] == f"/grupos/{gid}"
    assert b.get(f"/grupos/{gid}").status_code == 200
    with web_ctx.sesiones() as db:
        assert db.query(MiembroGrupo).filter_by(grupo_id=gid).count() == 2
        assert tk not in {i.token_hash for i in db.query(InvitacionGrupo)}   # solo hash


def test_unirse_requiere_sesion_y_liga_valida(web_ctx):
    a = sesion(web_ctx, "a@x.com")
    gid = crear(a)
    tk = liga(a, gid)
    anon = web_ctx.cliente()
    assert anon.get(f"/grupos/unirse/{tk}").headers["location"] == "/entrar"
    assert anon.get("/grupos").headers["location"] == "/entrar"
    b = sesion(web_ctx, "b@x.com")
    assert b.get("/grupos/unirse/malo").status_code == 404
    assert post(b, "/grupos/unirse/malo").status_code == 404


def test_no_miembro_recibe_404_en_todo(web_ctx):
    a, c = sesion(web_ctx, "a@x.com"), sesion(web_ctx, "c@x.com")
    gid = crear(a)
    assert c.get(f"/grupos/{gid}").status_code == 404
    for ruta in ("invitar", "pausar", "salir"):
        assert post(c, f"/grupos/{gid}/{ruta}").status_code == 404
    assert post(c, f"/grupos/{gid}/quitar/1").status_code == 404
    assert "Los Fieras" not in c.get("/grupos").text


def test_post_sin_csrf_es_403(web_ctx):
    a = sesion(web_ctx, "a@x.com")
    assert a.post("/grupos/nuevo", data={"nombre": "X"}).status_code == 403


def test_quitar_y_salir(web_ctx):
    a, b, c = (sesion(web_ctx, f"{x}@x.com") for x in "abc")
    gid = crear(a)
    tk = liga(a, gid)
    post(b, f"/grupos/unirse/{tk}"), post(c, f"/grupos/unirse/{tk}")
    with web_ctx.sesiones() as db:
        ub = db.query(Usuario).filter_by(correo="b@x.com").one().id
    assert post(b, f"/grupos/{gid}/quitar/{ub}").status_code == 403   # no es admin
    assert post(a, f"/grupos/{gid}/quitar/{ub}").status_code == 303
    assert b.get(f"/grupos/{gid}").status_code == 404
    # la admin sale: c (la más antigua que queda) pasa a admin
    assert post(a, f"/grupos/{gid}/salir").headers["location"] == "/grupos"
    with web_ctx.sesiones() as db:
        m = db.query(MiembroGrupo).filter_by(grupo_id=gid).one()
        assert m.rol == "admin"
    post(c, f"/grupos/{gid}/salir")
    with web_ctx.sesiones() as db:
        assert db.get(Grupo, gid) is None and db.query(InvitacionGrupo).count() == 0


def test_removing_a_member_writes_the_same_neutral_left_line(web_ctx):
    from web.modelos import ChatMensaje
    a, b = (sesion(web_ctx, f"{x}@x.com") for x in "ab")
    gid = crear(a)
    post(b, f"/grupos/unirse/{liga(a, gid)}")
    with web_ctx.sesiones() as db:
        ub = db.query(Usuario).filter_by(correo="b@x.com").one().id
    assert post(a, f"/grupos/{gid}/quitar/{ub}").status_code == 303
    with web_ctx.sesiones() as db:
        lineas = [m for m in db.query(ChatMensaje).filter_by(grupo_id=gid) if (m.dato or {}).get("tipo") == "salio"]
        assert len(lineas) == 1 and lineas[0].autor_id == ub


def test_cambiar_el_nombre_solo_el_admin(web_ctx):
    a, b, c = (sesion(web_ctx, f"{x}@x.com") for x in "abc")
    gid = crear(a)
    post(b, f"/grupos/unirse/{liga(a, gid)}")
    assert "/grupos/%d/nombre" % gid in a.get(f"/grupos/{gid}").text and "/nombre" not in b.get(f"/grupos/{gid}").text   # solo el admin ve el formulario
    assert post(b, f"/grupos/{gid}/nombre", nombre="Mío").status_code == 403   # miembro, no admin
    assert post(c, f"/grupos/{gid}/nombre", nombre="Ajeno").status_code == 404   # ni miembro
    assert post(a, f"/grupos/{gid}/nombre", nombre="   ").status_code == 400    # vacío
    r = post(a, f"/grupos/{gid}/nombre", nombre="  Las   Fieras " + "x" * 80)
    assert r.status_code == 303 and r.headers["location"] == f"/grupos/{gid}?guardado=1"
    with web_ctx.sesiones() as db:
        nombre = db.get(Grupo, gid).nombre
    assert nombre.startswith("Las Fieras x") and len(nombre) == 60   # espacios juntos y tope de 60
    assert nombre in b.get(f"/grupos/{gid}").text


def test_pausar(web_ctx):
    a = sesion(web_ctx, "a@x.com")
    gid = crear(a)
    post(a, f"/grupos/{gid}/pausar", pausado="1")
    with web_ctx.sesiones() as db:
        assert db.query(MiembroGrupo).one().pausado is True
    assert "grupo" in a.get(f"/grupos/{gid}").text.lower()
    post(a, f"/grupos/{gid}/pausar", pausado="0")
    with web_ctx.sesiones() as db:
        assert db.query(MiembroGrupo).one().pausado is False


def test_foto_la_ven_quienes_comparten_grupo(web_ctx):
    a, b, c = (sesion(web_ctx, f"{x}@x.com") for x in "abc")
    with web_ctx.sesiones() as db:
        ua = db.query(Usuario).filter_by(correo="a@x.com").one().id
        perfil.guardar_foto(db, ua, perfil.procesar_foto(con_exif_gps()))
        db.commit()
    assert b.get(f"/perfil/foto/{ua}").status_code == 404
    gid = crear(a)
    post(b, f"/grupos/unirse/{liga(a, gid)}")
    assert b.get(f"/perfil/foto/{ua}").status_code == 200
    assert c.get(f"/perfil/foto/{ua}").status_code == 404
    assert f"/perfil/foto/{ua}" in b.get(f"/grupos/{gid}").text


def test_borrar_cuenta_limpia_grupos(web_ctx):
    from web import cuenta
    a, b = sesion(web_ctx, "a@x.com"), sesion(web_ctx, "b@x.com")
    gid = crear(a)
    post(b, f"/grupos/unirse/{liga(a, gid)}")
    with web_ctx.sesiones() as db:
        cuenta.borrar_cuenta(db, db.query(Usuario).filter_by(correo="a@x.com").one())
    with web_ctx.sesiones() as db:
        assert db.query(MiembroGrupo).one().rol == "admin"
        assert db.get(Grupo, gid).creado_por is None
    assert b.get(f"/grupos/{gid}").status_code == 200


def test_tarjetas_pausa_y_sin_plan_solo_campos_permitidos(web_ctx):
    from web import grupos_resumen
    a, b = sesion(web_ctx, "a@x.com"), sesion(web_ctx, "b@x.com")
    gid = crear(a)
    post(b, f"/grupos/unirse/{liga(a, gid)}")
    pag = a.get(f"/grupos/{gid}").text
    assert pag.count("Sin plan todavía") == 2
    post(b, f"/grupos/{gid}/pausar", pausado="1")
    pag = a.get(f"/grupos/{gid}").text
    assert "En pausa" in pag and pag.count("Sin plan todavía") == 1
    with web_ctx.sesiones() as db:
        ms = [(m, db.get(Usuario, m.usuario_id)) for m in db.query(MiembroGrupo).filter_by(grupo_id=gid)]
        for c in grupos_resumen.tarjetas(db, ms).values():
            assert set(c) == grupos_resumen.CAMPOS
            if c["estado"] != "ok":
                assert c["meta"] is None and c["adherencia"] is None and c["dias"] == [] and c["ultima"] is None


def test_tarjeta_con_plan_solo_campos_permitidos(web_ctx, monkeypatch):
    from web import grupos_resumen
    a = sesion(web_ctx, "a@x.com")
    gid = crear(a)
    data = {"generado": "2026-11-26T08:00", "semana_hoy_idx": 0, "ultima_corrida": {"fecha": "2026-11-24", "fc_prom": 150},
            "plan": {"eventos": [{"tipo": "carrera", "desde": "2027-01-10", "nombre": "10K"}]},
            "semanas_hoy": [{"estado": "actual", "n": 5, "plan": {"total": 3, "hechas": 2},
                             "dias": [{"fecha": f"2026-11-{23 + i}", "corrida": {"minutos": 30} if i in (1, 3) else None} for i in range(7)]}]}
    monkeypatch.setattr(grupos_resumen.calculo, "calcular_base", lambda db, u, *a: data)
    with web_ctx.sesiones() as db:
        from web.modelos import Ajustes, Plan
        u = db.query(Usuario).filter_by(correo="a@x.com").one()
        db.add(Ajustes(usuario_id=u.id, config={})); db.add(Plan(usuario_id=u.id, plan={"weeks": []})); db.commit()
        m = db.query(MiembroGrupo).filter_by(grupo_id=gid).one()
        c = grupos_resumen.tarjeta_de(db, u, m)
    assert set(c) == grupos_resumen.CAMPOS and c["estado"] == "ok"
    assert c["meta"] == "10K" and c["etapa_n"] == 5 and c["ultima"] == "2026-11-24"
    assert c["dias"][1] == "hecha" and c["dias"][2] == "libre" and c["dias"][4] == "futuro"
    pag = a.get(f"/grupos/{gid}").text
    assert "10K" in pag and "Semana 5" in pag and "Adherencia 67%" in pag and "24 nov 2026" in pag
    assert not re.search(r"\b150\b", pag)   # la FC no sale (\b: un token CSRF al azar puede llevar "150" dentro)


def test_tarjeta_sin_plan_usa_semana_libre(web_ctx, monkeypatch):
    from web import grupos_resumen
    a = sesion(web_ctx, "a@x.com")
    gid = crear(a)
    sl = {"actividades": 3, "minutos": 95.4, "racha_semanas": 4, "km": 9, "nombre": "Ruta secreta",
          "dias": [{"actividades": [{"nombre": "Correr", "minutos": 30}] if i in (0, 2, 3) else [], "futuro": i > 3} for i in range(7)]}
    monkeypatch.setattr(grupos_resumen.calculo, "calcular_base", lambda db, u, *a: {"semana_libre": sl})
    with web_ctx.sesiones() as db:
        u = db.query(Usuario).filter_by(correo="a@x.com").one()
        u.sin_plan = True
        db.commit()
        m = db.query(MiembroGrupo).filter_by(grupo_id=gid).one()
        c = grupos_resumen.tarjeta_de(db, u, m)
    assert set(c) == grupos_resumen.CAMPOS and c["estado"] == "libre"
    assert c["dias"] == ["hecha", "libre", "hecha", "hecha", "futuro", "futuro", "futuro"]
    assert c["libre"] == {"actividades": 3, "minutos": 95, "racha": 4}
    pag = a.get(f"/grupos/{gid}").text
    assert "3 actividades · 95 min esta semana" in pag and "Racha: 4 semanas activas" in pag
    assert "Ruta secreta" not in pag


def _t(uid, km=0, minutos=0, otras=None, hechas=None, total=3, estado="ok", carrera=None, racha=0):
    return {"usuario_id": uid, "estado": estado, "carrera": carrera, "racha": racha,
            "semana": None if estado == "pausa" else {"km": km, "minutos": minutos, "otras": otras or {}, "extra_min": 0},
            "progreso": {"hechas": hechas, "total": total} if hechas is not None else None}


def test_total_e_insignias_empates_y_ceros():
    from web import grupos_resumen as g
    ts = [_t(1, 10, 60, hechas=2), _t(2, 10, 50, hechas=2), _t(3, 0, 0), _t(4, 99, 99, estado="pausa")]
    assert g.total_grupo(ts) == {"km": 20.0, "minutos": 110}   # la pausa no suma
    ins = {i["clave"]: i["usuario_ids"] for i in g.insignias(ts, {1: {"larga": 40}, 2: {"larga": 40}, 3: {"larga": 0}})}
    assert ins == {"mas_constante": [1, 2], "mas_km": [1, 2], "corrida_mas_larga": [1, 2]}   # empate: todos; el 0 no gana
    assert g.insignias([_t(1, 5, 30, hechas=1), _t(2)], {}) == []                              # solo 1 con actividad
    assert g.insignias([_t(1, 5, 30), _t(2, 3, 20, estado="pausa")], {}) == []                 # la pausa no cuenta
    assert [i["clave"] for i in g.insignias([_t(1, 5, 30), _t(2, 0, 20)], {1: {"larga": 30}, 2: {"larga": 0}})] == ["mas_km", "corrida_mas_larga"]


def test_novedades_cada_tipo_max_3_y_pausa():
    from web import grupos_resumen as g
    h = {"hoy": "2026-11-26", "ini_sem": "2026-11-23", "completa_ahora": True, "completa_antes": False, "record": 8.5,
         "racha": 3, "n": 5, "n_antes": 4, "total": 12, "larga": 40}
    t = _t(1, 8, 60, hechas=3, carrera={"nombre": "10K", "dias": 5}, racha=3)
    nov = g.novedades([t], {1: h})
    assert [n["tipo"] for n in nov] == ["semana_completa", "record_distancia", "carrera_cerca"]   # máx. 3, lo más nuevo primero (racha, de la semana pasada, queda fuera)
    assert nov[0]["datos"] == {"n": 5, "total": 12} and nov[1]["datos"] == {"km": 8.5} and nov[2]["datos"] == {"dias": 5}
    assert [n["tipo"] for n in g.novedades([_t(1, racha=3)], {1: {**h, "completa_ahora": False, "record": None}})] == ["racha"]
    assert [n["tipo"] for n in g.novedades([_t(1, carrera={"nombre": "10K", "dias": 7})], {1: {**h, "completa_ahora": False, "record": None, "racha": 1}})] == ["carrera_cerca"]
    assert g.novedades([_t(1, carrera={"nombre": "x", "dias": 8})], {1: {**h, "completa_ahora": False, "record": None, "racha": 0}}) == []
    antes = g.novedades([t], {1: {**h, "completa_ahora": False, "completa_antes": True, "record": None, "racha": 0}})
    assert next(n for n in antes if n["tipo"] == "semana_completa")["datos"] == {"n": 4, "total": 12}                                    # semana pasada completada
    pausa = {**t, "estado": "pausa"}
    assert g.novedades([pausa], {1: h}) == []                                            # la pausa no aparece


def test_tarjeta_nuevos_campos_racha_record_carrera(web_ctx, monkeypatch):
    from web import grupos_resumen
    a = sesion(web_ctx, "a@x.com")
    gid = crear(a)
    def sem(est, n, hechas, total=3, **extra):
        return {"estado": est, "n": n, "inicio": f"2026-11-{2 + 7 * (n - 1):02d}", "plan": {"total": total, "hechas": hechas},
                "stats": {"km": 12.34, "minutos": 80}, "dias": [{"fecha": "x", "corrida": {"minutos": 40} if i == 0 else None,
                                                                 "otras": [{"cat": "fuerza", "minutos": 30}] if i == 2 else []} for i in range(7)], **extra}
    data = {"generado": "2026-11-26T08:00", "semana_hoy_idx": 3, "ultima_corrida": None,
            "plan": {"inicio": "2026-11-02", "eventos": [{"tipo": "carrera", "desde": "2026-12-01", "nombre": "10K"}],
                     "semanas": [{}] * 12, "largo": 12},
            "racha": {"semanas": 2, "modo": "plan"},
            "progreso": {"corridas": [{"fecha": "2026-11-05", "km": 5.0}, {"fecha": "2026-11-24", "km": 7.0}]},
            "semanas_hoy": [sem("pasada", 1, 1), sem("pasada", 2, 3), sem("pasada", 3, 2), sem("actual", 4, 3, inicio="2026-11-23")]}
    monkeypatch.setattr(grupos_resumen.calculo, "calcular_base", lambda db, u, *a: data)
    with web_ctx.sesiones() as db:
        from web.modelos import Ajustes, Plan
        u = db.query(Usuario).filter_by(correo="a@x.com").one()
        db.add(Ajustes(usuario_id=u.id, config={})); db.add(Plan(usuario_id=u.id, plan={"weeks": []})); db.commit()
        ms = [(m, u) for m in db.query(MiembroGrupo).filter_by(grupo_id=gid)]
        r = grupos_resumen.resumen(db, ms)
    c = r["tarjetas"][u.id]
    assert set(c) == grupos_resumen.CAMPOS
    assert c["semana"] == {"km": 12.3, "minutos": 80, "otras": {"fuerza": 1}, "extra_min": 30, "corridas": 1}
    assert c["plan"] == {"n": 4, "total": 12, "pct": 33} and c["progreso"] == {"hechas": 3, "total": 3, "pct": 100}
    assert c["racha"] == 2 and c["carrera"] == {"nombre": "10K", "dias": 5}
    assert len(r["novedades"]) == 3
    assert {n["tipo"] for n in r["novedades"]} <= {"semana_completa", "record_distancia", "racha", "carrera_cerca"}
    assert all(set(n) == {"tipo", "usuario_id", "datos"} for n in r["novedades"])
    assert r["total"] == {"km": 12.3, "minutos": 110} and r["insignias"] == []   # una sola persona: sin insignias


def _dos(web_ctx):
    a, b = sesion(web_ctx, "a@x.com"), sesion(web_ctx, "b@x.com")
    gid = crear(a)
    post(b, f"/grupos/unirse/{liga(a, gid)}")
    with web_ctx.sesiones() as db:
        ua = db.query(Usuario).filter_by(correo="a@x.com").one().id
        ub = db.query(Usuario).filter_by(correo="b@x.com").one().id
    return a, b, gid, ua, ub


def test_api_requiere_sesion_y_miembro(web_ctx):
    a, b, gid, ua, ub = _dos(web_ctx)
    anon = web_ctx.cliente()
    assert anon.get("/api/grupos").status_code == 401 and anon.get(f"/api/grupos/{gid}").status_code == 401
    c = sesion(web_ctx, "c@x.com")
    assert c.get(f"/api/grupos/{gid}").status_code == 404 and c.get("/api/grupos").json() == []
    lista = [{k: v for k, v in x.items() if k not in ("chat", "caras")} for x in a.get("/api/grupos").json()]   # `chat` y `caras` los cubren sus pruebas
    assert lista == [{"id": gid, "nombre": "Los Fieras", "miembros_n": 2,
                      "cabezas": [{"foto": None, "color": 1}, {"foto": None, "color": 2}], "sin_leer": 0}]   # b sale aunque no lleve km


def test_api_forma_y_lista_blanca(web_ctx):
    from web import grupos_resumen
    a, b, gid, ua, ub = _dos(web_ctx)
    d = a.get(f"/api/grupos/{gid}").json()
    assert set(d) == {"grupo", "yo", "miembros", "total", "insignias", "novedades", "emoji_cat", "admin_url", "admin", "viaje", "monitos", "corridas"}
    assert d["grupo"] == {"id": gid, "nombre": "Los Fieras"} and d["yo"] == ua and d["admin_url"] == f"/grupos/{gid}" and d["admin"] is True
    assert "emojis" not in d and "reacciones" not in str(d)
    for m in d["miembros"]:
        assert set(m) == {"usuario_id", "nombre", "foto", "tarjeta"}
        assert set(m["tarjeta"]) <= grupos_resumen.CAMPOS
        assert m["foto"] is None


def test_ui_grupos_0_1_2(web_ctx):
    crear_usuario(web_ctx, "a@x.com", con_ajustes=True)
    a = entrar(web_ctx, web_ctx.cliente(), "a@x.com")
    n = lambda: a.get("/data.json").json()["ui"]["grupos"]   # noqa: E731
    assert n() == 0
    crear(a)
    assert n() == 1                     # fuera de la caché: se ve al momento
    crear(a, "Otro")
    assert n() == 2


def test_ui_vacios_grupos_crear_e_invitar(web_ctx):
    crear_usuario(web_ctx, "a@x.com", con_ajustes=True)
    a = entrar(web_ctx, web_ctx.cliente(), "a@x.com")
    v = lambda: a.get("/data.json").json()["ui"]["vacios"]["grupos"]   # noqa: E731
    assert v() == {"crear": "/grupos/nuevo", "invitar": "/grupos"}   # sin grupos la pestaña va igual
    gid = crear(a)
    assert v()["invitar"] == f"/grupos/{gid}"
    crear(a, "Otro")
    assert v()["invitar"] == "/grupos"   # con varios, a la lista


def test_pagina_trae_data_grupos_y_el_coach_no(web_ctx):
    crear_usuario(web_ctx, "a@x.com", con_ajustes=True)
    a = entrar(web_ctx, web_ctx.cliente(), "a@x.com")
    assert 'data-grupos="0"' in a.get("/").text
    crear(a)
    assert 'data-grupos="1"' in a.get("/").text
    crear(a, "Otro")
    assert 'data-grupos="2"' in a.get("/").text
    # el coach que ve a su atleta: sin atributo (= 0) y data.json con 0
    from ayudas import dar
    from ayudas import listo
    uid_a, atl = listo(web_ctx, "atl@x.com")
    crear(atl)
    uid_c, coach = listo(web_ctx, "coach@x.com", con_plan=False)
    dar(atl, "coach@x.com")
    assert "data-grupos" not in coach.get(f"/a/{uid_a}/").text
    ui = coach.get(f"/a/{uid_a}/data.json").json()["ui"]
    assert ui["grupos"] == 0 and ui["vacios"]["grupos"] is None


# ---------- Social S1: privacidad por persona ----------
def _uid(ctx, correo):
    with ctx.sesiones() as db:
        return db.query(Usuario).filter_by(correo=correo).one().id


def test_matriz_de_visibilidad_social(web_ctx):
    from web import permisos
    from web.modelos import Coach
    cls = {c: sesion(web_ctx, f"{c}@x.com") for c in "abcd"}   # a,b comparten grupo; c solo; d es coach de b
    gid = crear(cls["a"])
    post(cls["b"], f"/grupos/unirse/{liga(cls['a'], gid)}")
    ids = {c: _uid(web_ctx, f"{c}@x.com") for c in "abcd"}
    with web_ctx.sesiones() as db:
        db.add(Coach(atleta_id=ids["b"], coach_id=ids["d"]))
        db.commit()
        U = {c: db.get(Usuario, i) for c, i in ids.items()}
        v = lambda f, x, y: f(db, U[x], ids[y])  # noqa: E731
        for f in (permisos.puede_ver_social, permisos.puede_ver_actividades, permisos.puede_ver_plan):
            assert v(f, "a", "b") and v(f, "b", "a")          # comparten grupo, switches por defecto (sí)
            assert v(f, "a", "a")                              # uno mismo
            assert not v(f, "c", "a") and not v(f, "a", "c")   # sin grupo en común
            assert not f(db, None, ids["a"])
        assert permisos.puede_ver_actividades(db, U["d"], ids["b"]) and permisos.puede_ver_plan(db, U["d"], ids["b"])   # coach
        assert not permisos.puede_ver_social(db, U["d"], ids["b"])                                                     # coach no es grupo
        U["b"].compartir_actividades = False
        db.commit()
        assert not permisos.puede_ver_actividades(db, U["a"], ids["b"]) and permisos.puede_ver_plan(db, U["a"], ids["b"])
        assert permisos.puede_ver_actividades(db, U["b"], ids["b"]) and permisos.puede_ver_actividades(db, U["d"], ids["b"])
        assert permisos.puede_ver_social(db, U["a"], ids["b"])   # apagar actividades no te saca del grupo
        U["b"].compartir_plan = False
        db.commit()
        assert not permisos.puede_ver_plan(db, U["a"], ids["b"]) and permisos.puede_ver_plan(db, U["d"], ids["b"])
        U["a"].borrado = datetime(2026, 1, 1)
        assert not permisos.puede_ver_social(db, U["a"], ids["b"]) and not permisos.puede_ver_social(db, U["b"], ids["a"])


def test_ajustes_compartir_guarda_y_pide_csrf(web_ctx):
    a = sesion(web_ctx, "a@x.com")
    with web_ctx.sesiones() as db:
        u = db.query(Usuario).one()
        assert u.compartir_actividades is True and u.compartir_plan is True   # por defecto
        db.commit()
    assert a.post("/ajustes/compartir", data={"compartir_plan": "1"}).status_code == 403     # sin CSRF
    pag = a.get("/ajustes").text.replace("\n", " ")
    t = csrf_de(pag)
    assert 'name="compartir_actividades" value="1" checked' in pag and 'name="compartir_plan" value="1" checked' in pag
    r = a.post("/ajustes/compartir", data={"csrf": t, "compartir_plan": "1"})   # actividades desmarcado
    assert r.status_code == 303
    with web_ctx.sesiones() as db:
        u = db.query(Usuario).one()
        assert (u.compartir_actividades, u.compartir_plan) == (False, True)
    assert 'name="compartir_actividades" value="1" checked' not in a.get("/ajustes").text.replace("\n", " ")
    assert web_ctx.cliente().post("/ajustes/compartir", data={"csrf": "x"}).status_code in (303, 403)


def test_tarjeta_respeta_los_interruptores(web_ctx):
    from web import grupos_resumen as gr
    u = Usuario(correo="z@x.com", compartir_actividades=False, compartir_plan=False)
    t = {"usuario_id": 1, "estado": "ok", "meta": "10K", "etapa_n": 3, "adherencia": 80, "dias": ["hecha", "libre"], "ultima": "2026-11-20",
         "libre": None, "semana": {"km": 12.0, "minutos": 90, "otras": {"hiit": 2}, "extra_min": 40, "corridas": 3}, "plan": {"n": 3, "total": 12},
         "progreso": {"hechas": 2, "total": 4}, "racha": 3, "carrera": {"nombre": "10K", "dias": 5}}
    h = {"larga": 50, "record": 8.0, "racha": 3, "completa_ahora": True, "completa_antes": True}
    t2, h2 = gr.aplicar_privacidad(u, t, h)
    assert t2["semana"] == {"km": 12.0, "minutos": 90, "otras": {}, "extra_min": 40, "corridas": 0}        # solo totales
    assert t2["dias"] == [] and t2["ultima"] is None and t2["plan"] is None and t2["progreso"] is None
    assert t2["meta"] is None and t2["carrera"] is None and t2["adherencia"] is None and t2["racha"] is None
    assert h2["larga"] == 0 and h2["record"] is None and h2["completa_ahora"] is False and h2["racha"] == 0
    assert t["dias"] and h["larga"] == 50                                                      # no muta la entrada
    t3, _ = gr.aplicar_privacidad(Usuario(correo="y@x.com", compartir_actividades=True, compartir_plan=True), t, h)
    assert t3 == t


def test_invitar_es_un_boton_que_copia_la_liga(web_ctx):
    a = sesion(web_ctx, "a@x.com")
    gid = crear(a)
    antes = a.get(f"/grupos/{gid}").text
    assert 'data-copiar-liga="grupo-liga"' in antes and "Crear invitación" in antes and "data-liga" not in antes
    t = post(a, f"/grupos/{gid}/invitar").text
    assert re.search(r'<code data-liga class="liga-sel">[^<]*/grupos/unirse/[\w-]+</code>', t)   # V: the link is on the page, selectable (not hidden)
    assert "data-copiar" in t and "/estaticos/copiar_liga.js" in t
    assert 'data-compartir="Compartir invitación"' in t and 'data-original="Copiar invitación"' in t   # share when the phone can, copy if not
    assert t.count("Crear invitación") == 0 and "Crear otra invitación" in t


def test_semana_monitos_orden_lineas_y_privacidad(web_ctx):
    from web import grupos_resumen as gr

    def par(i, nombre, comparte=True):
        return (MiembroGrupo(grupo_id=1, usuario_id=i), Usuario(id=i, correo=f"{nombre}@x.com", compartir_actividades=comparte)), nombre

    def tarj(i, km=0, otras=None, corridas=0, estado="ok"):
        return {"usuario_id": i, "estado": estado, "semana": None if estado == "pausa" else {"km": km, "minutos": 0, "otras": otras or {}, "extra_min": 0, "corridas": corridas}}

    ps = [par(1, "Zeta"), par(2, "Ana"), par(3, "Beto"), par(4, "Cris", comparte=False), par(5, "Dana"), par(6, "Eli")]
    miembros = [p for p, _ in ps]
    nombres = {u.id: n for (_, u), n in ps}
    tarjetas = {1: tarj(1, 14.2, {"gym": 2, "crossfit": 1}, 1), 2: tarj(2, 14.2, corridas=1), 3: tarj(3, 0, {"gym": 1}), 4: tarj(4, 99.0, {"gym": 5}, 3),
                5: tarj(5), 6: tarj(6, estado="pausa")}
    r = gr.semana_monitos(miembros, tarjetas, "es", nombres)
    assert [uid for uid, _ in sorted(r.items(), key=lambda x: x[1]["orden"])] == [1, 2, 3, 4, 5, 6]   # km, sesiones, nombre
    assert r[1] == {"km": "14.2 km", "ses": "4 sesiones", "orden": 0} and r[2]["ses"] == "1 sesión" and r[3] == {"km": "", "ses": "1 sesión", "orden": 2}
    assert r[5]["km"] == "Aún nada" and r[5]["ses"] == "" and r[6]["km"] == "En pausa"
    assert r[4]["km"] == "" and r[4]["ses"] == ""   # no comparte actividades: sin números


def test_monitos_con_lineas(web_ctx):
    a, b, gid, ua, ub = _dos(web_ctx)
    d = a.get(f"/api/grupos/{gid}").json()
    assert "cada_quien" not in d
    assert len(d["monitos"]) == 2 and all({"km", "ses", "orden"} <= set(x) for x in d["monitos"])
    assert all({"km", "ses", "orden"} <= set(x) for x in b.get(f"/api/grupos/{gid}").json()["monitos"])


def _rellenar(ctx, gid, hasta):
    """Add members straight to the table until the group has `hasta` people."""
    with ctx.sesiones() as db:
        n = db.query(MiembroGrupo).filter_by(grupo_id=gid).count()
        for i in range(hasta - n):
            u = Usuario(correo=f"rel{i}@x.com", nombre=f"Rel{i}", apellido="P")
            db.add(u)
            db.flush()
            db.add(MiembroGrupo(grupo_id=gid, usuario_id=u.id))
        db.commit()


def test_el_septimo_no_entra_y_el_sexto_si(web_ctx):
    from web import grupos
    assert grupos.MAX_MIEMBROS == 6
    a, b, c = sesion(web_ctx, "a@x.com"), sesion(web_ctx, "b@x.com"), sesion(web_ctx, "c@x.com")
    gid = crear(a)
    tk = liga(a, gid)
    _rellenar(web_ctx, gid, 5)
    assert post(b, f"/grupos/unirse/{tk}").headers["location"] == f"/grupos/{gid}"   # the 6th
    r = post(c, f"/grupos/unirse/{tk}")                                            # the 7th
    assert r.status_code == 403 and "lleno" in r.text.lower()
    assert "6 personas" in r.text and "/grupos/nuevo" in r.text   # says how many fit and offers to make your own
    assert "6 de 6" in a.get(f"/grupos/{gid}").text   # the members are told before sharing the link
    with web_ctx.sesiones() as db:
        assert db.query(MiembroGrupo).filter_by(grupo_id=gid).count() == 6


def test_un_grupo_que_ya_tenia_8_sigue_igual(web_ctx):
    a, b = sesion(web_ctx, "a@x.com"), sesion(web_ctx, "b@x.com")
    gid = crear(a)
    tk = liga(a, gid)
    _rellenar(web_ctx, gid, 8)
    assert post(b, f"/grupos/unirse/{tk}").status_code == 403   # nobody new
    assert a.get(f"/grupos/{gid}").status_code == 200           # the group still works
    assert len(a.get(f"/api/grupos/{gid}").json()["monitos"]) == 8   # and all 8 are shown
    with web_ctx.sesiones() as db:
        assert db.query(MiembroGrupo).filter_by(grupo_id=gid).count() == 8   # nobody removed


def test_member_count_is_singular_with_one_person_and_plural_with_two(web_ctx):
    a, b = sesion(web_ctx, "a@x.com"), sesion(web_ctx, "b@x.com")
    gid = crear(a)
    assert "1 de 6 personas<" in a.get(f"/grupos/{gid}").text   # the page always says how many fit
    assert "1 persona" in a.get("/grupos").text and "1 personas" not in a.get("/grupos").text
    post(b, f"/grupos/unirse/{liga(a, gid)}")
    assert "2 de 6 personas<" in a.get(f"/grupos/{gid}").text


def test_plural_keys_exist_in_both_languages_for_group_counts():
    from dashboard import i18n

    for clave in ("grupos.personas", "grupos.inv_personas", "sitio.inv.personas", "grupos.libre", "grupos.racha", "sitio.gr.racha",
                  "sitio.gr.p.graf", "sitio.gr.p.graf_km"):
        for idioma in ("es", "en"):
            uno, varios = (i18n.t(f"{clave}_{x}", idioma, n=n, min=5) for x, n in (("1", 1), ("n", 3)))
            assert "{" not in uno + varios and uno != varios


def test_free_week_card_counts_logged_walks(web_ctx):
    """C: the group page reads the app clock (the simulation and the tests move it), so the walks of «this week» are counted."""
    from ayudas import listo
    uid, cl = listo(web_ctx, con_plan=False)
    gid = crear(cl)
    for dia, km, minutos in (("hoy", "3.2", "40"), ("ayer", "2", "30")):
        assert cl.post("/caminata/nueva", data={"csrf": csrf_de(cl.get("/caminata/nueva").text), "dia": dia, "km": km, "h": "",
                                                "min": minutos}).status_code in (200, 303)
    with web_ctx.sesiones() as db:
        db.get(Usuario, uid).sin_plan = True
        db.commit()
    assert "2 actividades · 70 min esta semana" in cl.get(f"/grupos/{gid}").text


def test_card_with_plan_starting_next_monday_is_not_sin_plan(web_ctx):
    from dashboard.ajustes import normalizar_config
    """D: a confirmed plan that starts next Monday says so, not «Sin plan todavía»."""
    from ayudas import listo
    uid, cl = listo(web_ctx)
    gid = crear(cl)
    with web_ctx.sesiones() as db:
        import copy
        import planes_v6
        from ayudas import CONFIG
        from web.modelos import Ajustes, Plan
        cfg = copy.deepcopy(CONFIG)
        cfg["corrida"]["inicio"] = "2026-11-30"
        db.get(Ajustes, uid).config = cfg
        db.get(Plan, uid).plan = planes_v6.generar(normalizar_config(cfg))
        db.commit()
    assert "Su plan empieza el 30 nov 2026" in cl.get(f"/grupos/{gid}").text and "Sin plan todavía" not in cl.get(f"/grupos/{gid}").text


def test_joining_a_group_writes_one_system_line_in_its_chat(web_ctx):
    """AA: exactly one «<name> entró al grupo» line (`chat.linea_de_membresia`); joining twice or reloading writes no second one."""
    a, b = sesion(web_ctx, "a@x.com"), sesion(web_ctx, "b@x.com")
    gid = crear(a)
    tk = liga(a, gid)
    assert post(b, f"/grupos/unirse/{tk}").headers["location"] == f"/grupos/{gid}"
    post(b, f"/grupos/unirse/{tk}")   # already a member: nothing more
    lineas = [m["texto"] for m in a.get(f"/api/grupos/{gid}/chat").json()["mensajes"] if m["tipo"] == "auto"]
    assert len(lineas) == 1 and lineas[0].endswith("entró al grupo") and len(lineas[0]) > len("entró al grupo")


def test_leaving_a_group_asks_for_confirmation(web_ctx):
    """The leave form carries the site's confirmation dialog: one stray tap must not take the person out of the group."""
    from tests import ayudas
    a, _b, _c, gid = ayudas.tres(web_ctx)
    html = a.get(f"/grupos/{gid}").text
    assert f'action="/grupos/{gid}/salir" data-confirmar="' in html
    assert "/estaticos/confirmar.js" in html


def test_member_with_a_paused_plan_reads_plan_en_pausa_not_sin_plan(web_ctx):
    """Simulation 2: a paused plan (sick or hurt) showed «Sin plan todavía» in the group member list."""
    from ayudas import listo
    from web import grupos_resumen
    uid, cl = listo(web_ctx)
    cl.post("/plan/enfermedad", data={"csrf": __import__("re").search(r'name="csrf" value="([^"]+)"', cl.get("/plan/acciones").text).group(1),
                                      "tipo": "lesion", "desde": "2026-11-20"})
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        m = MiembroGrupo(grupo_id=0, usuario_id=uid, rol="miembro", pausado=False)
        c = grupos_resumen.tarjetas(db, [(m, u)])[uid]
    assert c["estado"] == "plan_pausa"


def test_expired_invitation_says_so_before_signing_up_and_never_traps_the_person(web_ctx):
    """Simulation 3: a 68-year-old opened an 8-day-old link, signed up through four screens and only then read «ya venció»; the remembered
    link then sent every visit to Inicio back to that dead page."""
    from datetime import timedelta
    a = sesion(web_ctx, "a@x.com")
    tk = liga(a, crear(a))
    with web_ctx.sesiones() as db:
        for inv in db.query(InvitacionGrupo).all():
            inv.expira = inv.expira - timedelta(days=30)
        db.commit()
    anon = web_ctx.cliente()
    r = anon.get(f"/grupos/unirse/{tk}")
    assert r.status_code == 404 and "oauth_volver" not in r.headers.get("set-cookie", "")   # told at once, nothing remembered
    assert "ya venció" in r.text and 'href="/entrar"' in r.text
    b = sesion(web_ctx, "b@x.com")
    b.cookies.set("oauth_volver", f"/grupos/unirse/{tk}")   # someone who started signing up while the link was alive
    r = b.get(f"/grupos/unirse/{tk}")
    assert r.status_code == 404 and "oauth_volver=" in r.headers.get("set-cookie", "")       # the dead link is forgotten
    assert 'href="/"' in r.text


def test_unirme_dice_quien_invita_y_explica_en_una_sola_frase_lo_que_ve_el_grupo(web_ctx):
    a, b = sesion(web_ctx, "a@x.com"), sesion(web_ctx, "b@x.com")
    with web_ctx.sesiones() as db:
        db.get(Usuario, db.query(Usuario).filter_by(correo="a@x.com").one().id).nombre = "Sofía"
        db.commit()
    gid = crear(a)
    html = b.get(f"/grupos/unirse/{liga(a, gid)}").text
    assert "Sofía te invita al grupo «Los Fieras»." in html
    assert "Te invitaron al grupo" not in html
    assert "el grupo verá tu nombre, tu foto, tus caminatas y corridas y tu plan, si tienes uno" in html
    assert "tus grupos verán" not in html   # the old pair of sentences that seemed to contradict each other
    assert html.count("Al unirte") == 1


def test_group_page_member_names_open_their_profile(web_ctx):
    a, b = sesion(web_ctx, "a@x.com"), sesion(web_ctx, "b@x.com")
    gid = crear(a)
    post(b, f"/grupos/unirse/{liga(a, gid)}")
    page = a.get(f"/grupos/{gid}").text
    with web_ctx.sesiones() as db:
        ids = [m.usuario_id for m in db.query(MiembroGrupo).filter_by(grupo_id=gid)]
    assert "2 de 6 personas" in page
    for uid in ids:
        assert f'href="/#juntos/persona/{uid}"' in page


def test_removed_member_cannot_come_back_with_an_old_link(web_ctx):
    a, b = sesion(web_ctx, "a@x.com"), sesion(web_ctx, "b@x.com")
    gid = crear(a)
    post(b, f"/grupos/unirse/{liga(a, gid)}")
    own_link = liga(b, gid)   # any member can make one
    with web_ctx.sesiones() as db:
        ub = db.query(Usuario).filter_by(correo="b@x.com").one().id
    assert post(a, f"/grupos/{gid}/quitar/{ub}").status_code == 303
    post(b, f"/grupos/unirse/{own_link}")
    assert b.get(f"/grupos/{gid}").status_code == 404
    # The group can still invite: a fresh link works for someone else.
    c = sesion(web_ctx, "c@x.com")
    post(c, f"/grupos/unirse/{liga(a, gid)}")
    assert c.get(f"/grupos/{gid}").status_code == 200


def test_creating_a_group_needs_a_name_first(web_ctx):
    """Without a name the members list would show the creator's e-mail to everyone who joins."""
    from fastapi.testclient import TestClient
    with web_ctx.sesiones() as db:
        db.add(Usuario(correo="sinnombre@x.com"))
        db.commit()
    cl = entrar(web_ctx, TestClient(web_ctx.app, base_url="https://ahilallevas.test"), "sinnombre@x.com")
    token = csrf_de(cl.get("/perfil").text)
    r = cl.post("/grupos/nuevo", data={"csrf": token, "nombre": "Los Fieras"}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/perfil"
    with web_ctx.sesiones() as db:
        assert db.query(Grupo).count() == 0


def test_leave_group_warning_shows_only_after_tapping_the_button(web_ctx):
    """Sim6 B1: the red box «¿Salir de…?» was always visible like an open confirm; now it is the confirm step (data-confirmar)."""
    from test_web_viaje_grupo import Mundo
    m = Mundo(web_ctx)
    html = m.cl["Beto"].get(f"/grupos/{m.gid}").text
    assert 'class="confirmacion"' not in html
    assert "Conservas lo que ya ganaste" in html and 'data-confirmar="¿Salir de' in html
