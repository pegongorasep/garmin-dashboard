"""Viajes V3 (docs/PLAN_VIAJES.md): chat chiquito de las tarjetas. `/api/grupos` trae `chat` solo con interruptor; el orden de `ui.sencillo` lo cuenta."""
from web.modelos import ChatLeido, ChatMensaje, Usuario
from ayudas import post_grupos as post, tres, uid_de
from test_web_sencillo import grupo, mundo, sencillo


def dar_interruptor(web_ctx, correo):
    with web_ctx.sesiones() as db:
        db.query(Usuario).filter_by(correo=correo).one().es_admin = True
        db.commit()


def test_sin_interruptor_no_trae_chat(web_ctx):
    a, b, c, gid = tres(web_ctx)
    post(b, f"/api/grupos/{gid}/chat", texto="hola")
    lista = a.get("/api/grupos").json()
    assert "chat" not in lista[0] and lista[0]["sin_leer"] == 1


def test_con_interruptor_trae_los_dos_ultimos(web_ctx):
    a, b, c, gid = tres(web_ctx)
    dar_interruptor(web_ctx, "a@x.com")
    assert a.get("/api/grupos").json()[0]["chat"] == {"ultimos": [], "sin_leer": 0}
    for t in ("uno", "dos", "tres"):
        post(b, f"/api/grupos/{gid}/chat", texto=t)
    x = a.get("/api/grupos").json()[0]
    assert [m["texto"] for m in x["chat"]["ultimos"]] == ["dos", "tres"] and x["chat"]["sin_leer"] == 3 == x["sin_leer"]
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


def test_orden_nuevo_por_mensaje_y_tu_viaje_al_final(web_ctx):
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
