"""Viajes V3 (docs/PLAN_VIAJES.md): chat chiquito de las tarjetas. `/api/grupos` trae `chat` solo con interruptor; el orden de `ui.sencillo` lo cuenta."""
from web import viaje_sencillo
from web.modelos import ChatLeido, ChatMensaje, Usuario
from ayudas import post_grupos as post, tres, uid_de
from test_web_sencillo import grupo, mundo, sencillo


def dar_interruptor(web_ctx, correo):
    with web_ctx.sesiones() as db:
        db.query(Usuario).filter_by(correo=correo).one().es_admin = True
        db.commit()


def test_sin_interruptor_no_trae_chat(web_ctx, regla_vieja):
    a, b, c, gid = tres(web_ctx)
    post(b, f"/api/grupos/{gid}/chat", texto="hola")
    lista = a.get("/api/grupos").json()
    assert "chat" not in lista[0] and lista[0]["sin_leer"] == 1


def test_con_interruptor_trae_los_ultimos(web_ctx, regla_vieja):
    a, b, c, gid = tres(web_ctx)
    dar_interruptor(web_ctx, "a@x.com")
    assert a.get("/api/grupos").json()[0]["chat"] == {"ultimos": [], "sin_leer": 0}
    for t in ("cero", "uno", "dos", "tres", "cuatro"):
        post(b, f"/api/grupos/{gid}/chat", texto=t)
    x = a.get("/api/grupos").json()[0]
    assert [m["texto"] for m in x["chat"]["ultimos"]] == ["cero", "uno", "dos", "tres", "cuatro"] and x["chat"]["sin_leer"] == 5 == x["sin_leer"]
    assert "chat" not in b.get("/api/grupos").json()[0]   # b no tiene el interruptor


def test_ver_no_marca_leido_y_contestar_si(web_ctx):
    a, b, c, gid = tres(web_ctx)
    dar_interruptor(web_ctx, "a@x.com")
    post(b, f"/api/grupos/{gid}/chat", texto="hola")
    for _ in range(2):
        assert a.get("/api/grupos").json()[0]["chat"]["sin_leer"] == 1
    assert a.get(f"/api/grupos/{gid}/chat?previa=1").status_code == 200
    assert a.get("/api/grupos").json()[0]["chat"]["sin_leer"] == 1
    with web_ctx.sesiones() as db:
        assert db.query(ChatLeido).filter_by(grupo_id=gid, usuario_id=uid_de(web_ctx, "a@x.com")).count() == 0
    assert post(a, f"/api/grupos/{gid}/chat", texto="va").status_code == 200   # contestar marca leído
    x = a.get("/api/grupos").json()[0]
    assert x["chat"]["sin_leer"] == 0 and [m["texto"] for m in x["chat"]["ultimos"]] == ["hola", "va"]


def test_orden_nuevo_por_mensaje_y_tu_viaje_al_final(web_ctx, regla_vieja):
    m = mundo(web_ctx)
    g2 = grupo(m, "Alfa", "Ana", "Dora")
    m.elegir("progreso")                       # Los Fieras: Beto corre el 21
    m.corre("Beto", 21, 5.0)
    m.elegir("progreso", gid=g2)               # Alfa: Dora corre el 23 (más reciente)
    m.corre("Dora", 23, 3.0)
    personal = {"estado": "en_camino"}
    ids = lambda r: [v.get("grupo_id", "personal") for v in r["viajes"]]   # noqa: E731
    assert ids(sencillo(m, viaje=personal)) == [g2, m.gid, "personal"]
    with m.ctx.sesiones() as db:               # un mensaje de ahora en Los Fieras es lo más nuevo
        db.add(ChatMensaje(grupo_id=m.gid, autor_id=m.ids["Beto"], tipo="persona", texto="hola"))
        db.commit()
    assert ids(sencillo(m, viaje=personal)) == [g2, m.gid, "personal"]   # sin interruptor, el orden de siempre
    with m.ctx.sesiones() as db:
        db.get(Usuario, m.ids["Ana"]).es_admin = True
        db.commit()
    assert ids(sencillo(m, viaje=personal)) == [m.gid, g2, "personal"]
    assert ids(sencillo(m, viaje={"estado": "llego"}))[-1] == "personal"


def test_actividad_grupos_es_pura():
    assert viaje_sencillo.actividad_grupos({1: [10, 11], 2: [12], 3: []}, {10: 2, 11: 1, 12: 5}, {2: 1, 3: 4}) == {1: 3, 2: 6, 3: 4}


def test_el_grupo_con_mas_actividad_va_primero_aunque_el_otro_tenga_lo_mas_nuevo(web_ctx, regla_vieja):
    m = mundo(web_ctx)
    g2 = grupo(m, "Alfa", "Ana", "Dora")
    m.elegir("progreso")
    m.corre("Beto", 19, 5.0)                   # Los Fieras: 2 actividades, más viejas
    m.corre("Carla", 20, 4.0)
    m.elegir("progreso", gid=g2)
    m.corre("Dora", 23, 3.0)                   # Alfa: 1 actividad, la más nueva
    personal = {"estado": "en_camino"}
    ids = lambda r: [v.get("grupo_id", "personal") for v in r["viajes"]]   # noqa: E731
    assert ids(sencillo(m, viaje=personal)) == [g2, m.gid, "personal"]   # sin interruptor, por fecha
    with m.ctx.sesiones() as db:
        db.get(Usuario, m.ids["Ana"]).es_admin = True
        db.commit()
    assert ids(sencillo(m, viaje=personal)) == [m.gid, g2, "personal"]
    with m.ctx.sesiones() as db:               # mensajes de persona suman; los automáticos y los viejos no
        db.add_all([ChatMensaje(grupo_id=g2, autor_id=m.ids["Dora"], tipo="persona", texto="a"),
                    ChatMensaje(grupo_id=g2, autor_id=m.ids["Dora"], tipo="persona", texto="b"),
                    ChatMensaje(grupo_id=m.gid, tipo="auto", clave="x")])
        db.commit()
    assert ids(sencillo(m, viaje=personal)) == [g2, m.gid, "personal"]


def test_trae_hasta_veinte_mensajes_por_grupo(web_ctx):
    a, b, c, gid = tres(web_ctx)
    dar_interruptor(web_ctx, "a@x.com")
    with web_ctx.sesiones() as db:   # directo a la base: el POST tiene límite de ritmo
        db.add_all([ChatMensaje(grupo_id=gid, autor_id=uid_de(web_ctx, "b@x.com"), texto=f"m{i}") for i in range(25)])
        db.commit()
    t = [m["texto"] for m in a.get("/api/grupos").json()[0]["chat"]["ultimos"]]
    assert t == [f"m{i}" for i in range(5, 25)]
