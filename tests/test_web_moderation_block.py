"""Moderation M2: blocking. Neither person sees the other's content anywhere (one filter: `moderation.hidden`), the blocked person
is not told, group totals stay whole, unread counters ignore hidden messages, and unblocking from Ajustes brings everything back."""
from datetime import date

from ayudas import act, csrf_de, falso_calcular, ids_feed, post_grupos as post, tres, uid_de
from test_web_avisos_grupo import suscribir
from test_web_viaje_grupo import Mundo
from web import auth, cuenta, feed, grupos, viaje_grupo
from web.modelos import Bloqueo, MiembroGrupo, Usuario, ahora


def bloquear(cl, uid):
    return post(cl, "/api/bloqueos", id=str(uid))


def chat(cl, gid):
    return cl.get(f"/api/grupos/{gid}/chat").json()


def escribe(cl, gid, texto, **extra):
    r = post(cl, f"/api/grupos/{gid}/chat", texto=texto, **extra)
    assert r.status_code == 200
    return r.json()


def textos(cl, gid):
    return [m["texto"] for m in chat(cl, gid)["mensajes"]]


def desbloquear(cl, uid):
    return post(cl, f"/ajustes/bloqueos/{uid}/quitar")


# --- the API ---

def test_bloquear_api(web_ctx):
    a, b, c, gid = tres(web_ctx)   # c shares no group
    ua, ub, uc = (uid_de(web_ctx, f"{x}@x.com") for x in "abc")
    assert web_ctx.cliente().post("/api/bloqueos", data={"id": str(ub)}).status_code in (401, 403)
    assert bloquear(a, ua).status_code == 400            # yourself
    assert bloquear(a, uc).status_code == 404            # someone you cannot see
    assert bloquear(a, 99999).status_code == 404
    assert bloquear(a, "x").status_code == 404
    r = bloquear(a, ub)
    assert r.status_code == 200 and r.json()["repetido"] is False
    assert bloquear(a, ub).json()["repetido"] is True    # idempotent
    with web_ctx.sesiones() as db:
        assert [(x.bloqueador_id, x.bloqueado_id) for x in db.query(Bloqueo)] == [(ua, ub)]
    # the blocked person is not told: their own screens say nothing about it
    assert "bloque" not in b.get("/ajustes").text.lower()
    # only the blocker sees the list, and can lift it (the other cannot lift it)
    assert desbloquear(b, ua).status_code in (200, 303)
    with web_ctx.sesiones() as db:
        assert db.query(Bloqueo).count() == 1
    pag = a.get("/ajustes").text
    assert "/ajustes/bloqueos/%d/quitar" % ub in pag
    assert desbloquear(a, ub).status_code in (200, 303)
    with web_ctx.sesiones() as db:
        assert db.query(Bloqueo).count() == 0
    assert "/ajustes/bloqueos/" not in a.get("/ajustes").text


# --- chat ---

def test_chat_mensajes_en_ambos_sentidos_y_se_deshace(web_ctx):
    a, b, c, gid = tres(web_ctx)
    ua = uid_de(web_ctx, "a@x.com")
    escribe(a, gid, "de Ana")
    escribe(b, gid, "de Beto")
    escribe(a, gid, "otra de Ana")
    assert bloquear(b, ua).status_code == 200
    assert textos(b, gid) == ["de Beto"]                 # the blocker no longer sees Ana
    assert textos(a, gid) == ["de Ana", "otra de Ana"]   # the blocked person no longer sees Beto
    assert [m["id"] for m in chat(b, gid)["mensajes"]] and all(m["autor"]["id"] != ua for m in chat(b, gid)["mensajes"])
    # the chat strip of the group list too
    ultimos = lambda cl: [m["texto"] for m in cl.get("/api/grupos").json()[0]["chat"]["ultimos"]]   # noqa: E731
    assert ultimos(b) == ["de Beto"] and ultimos(a) == ["de Ana", "otra de Ana"]
    desbloquear(b, ua)
    assert textos(b, gid) == ["de Ana", "de Beto", "otra de Ana"]


def test_chat_foto_reacciones_y_picker(web_ctx, tmp_path):
    web_ctx.settings.fotos_dir = str(tmp_path)
    from test_web_chat_fotos import _jpeg_con_gps, enviar
    a, b, c, gid = tres(web_ctx)
    ua, ub = uid_de(web_ctx, "a@x.com"), uid_de(web_ctx, "b@x.com")
    j = enviar(a, gid, _jpeg_con_gps(), "mira").json()
    assert b.get(j["foto"]["url"]).status_code == 200
    mensaje_b = escribe(b, gid, "hola")
    assert post(a, f"/api/grupos/{gid}/chat/{mensaje_b['id']}/reaccion", emoji="👏").status_code == 200
    assert [r["emoji"] for r in next(m for m in chat(b, gid)["mensajes"] if m["id"] == mensaje_b["id"])["reacciones"]] == ["👏"]
    assert ub in [x["id"] for x in chat(a, gid)["miembros"]]   # the picker offers Beto
    bloquear(b, ua)
    assert b.get(j["foto"]["url"]).status_code == 404            # the photo is gone for the blocker
    assert a.get(j["foto"]["url"]).status_code == 200            # not for its author
    assert next(m for m in chat(b, gid)["mensajes"] if m["id"] == mensaje_b["id"])["reacciones"] == []   # Ana's reaction no longer counts
    assert ua not in [x["id"] for x in chat(b, gid)["miembros"]] and ub not in [x["id"] for x in chat(a, gid)["miembros"]]
    assert post(b, f"/api/grupos/{gid}/chat/{j['id']}/reaccion", emoji="🔥").status_code == 404


def test_menciones_y_nombres(web_ctx):
    a, b, c, gid = tres(web_ctx)
    ua, ub = uid_de(web_ctx, "a@x.com"), uid_de(web_ctx, "b@x.com")
    bloquear(b, ua)
    # the blocked person cannot mention the blocker (and neither the other way): it stays plain text, nobody is notified
    j = escribe(a, gid, f"hola @{{{ub}}}")
    assert "menciones" not in j and j["texto"] == f"hola @{ub}"
    j = escribe(b, gid, f"hola @{{{ua}}}")
    assert "menciones" not in j and j["texto"] == f"hola @{ua}"
    # a third person's message that mentions the blocked person reads «@alguien» to the blocker
    uc = uid_de(web_ctx, "c@x.com")
    with web_ctx.sesiones() as db:
        db.add(MiembroGrupo(grupo_id=gid, usuario_id=uc, rol="miembro"))
        db.commit()
    escribe(c, gid, f"@{{{ua}}} y @{{{ub}}}")
    assert chat(a, gid)["mensajes"][-1]["texto"].startswith("@Ana")
    assert chat(b, gid)["mensajes"][-1]["texto"].startswith("@alguien")


def test_sin_leer_no_cuenta_lo_oculto(web_ctx):
    a, b, c, gid = tres(web_ctx)
    ua = uid_de(web_ctx, "a@x.com")
    n = lambda cl: cl.get("/api/grupos").json()[0]["sin_leer"]   # noqa: E731
    m1 = escribe(a, gid, "uno")
    escribe(a, gid, "dos")
    assert n(b) == 2
    # a reported message does not count (M1 gap)
    assert post(b, "/api/reportes", tipo="chat_mensaje", id=str(m1["id"]), motivo="spam").status_code == 200
    assert n(b) == 1
    bloquear(b, ua)
    assert n(b) == 0   # everything of a blocked person: gone from the count
    escribe(a, gid, "tres")
    assert n(b) == 0
    desbloquear(b, ua)
    assert n(b) == 2   # «uno» stays reported; «dos» and «tres» count again


# --- feed ---

def test_feed_comentarios_reacciones_y_perfil(web_ctx, monkeypatch):
    a, b, c, gid = tres(web_ctx)
    ua, ub = uid_de(web_ctx, "a@x.com"), uid_de(web_ctx, "b@x.com")
    monkeypatch.setattr(feed.calculo, "calcular_base", falso_calcular({ua: [(1, act())], ub: [(1, act())]}))
    cl_a = next(x["clave"] for x in ids_feed(a)["items"] if x["usuario_id"] == ua)
    cl_b = next(x["clave"] for x in ids_feed(a)["items"] if x["usuario_id"] == ub)
    tok_b, tok_a = csrf_de(b.get("/grupos/nuevo").text), csrf_de(a.get("/grupos/nuevo").text)
    assert b.post("/api/juntos/comentar", data={"csrf": tok_b, "dueno": ua, "clave": cl_a, "texto": "va"}).status_code == 200
    assert b.post("/api/juntos/reaccionar", data={"csrf": tok_b, "dueno": ua, "clave": cl_a, "emoji": "👏"}).status_code == 200
    assert a.post("/api/juntos/reaccionar", data={"csrf": tok_a, "dueno": ub, "clave": cl_b, "emoji": "🔥"}).status_code == 200
    assert {x["usuario_id"] for x in ids_feed(a)["items"]} == {ua, ub}
    bloquear(a, ub)
    assert {x["usuario_id"] for x in ids_feed(a)["items"]} == {ua}   # the blocker does not see Beto's activities
    assert {x["usuario_id"] for x in ids_feed(b)["items"]} == {ub}   # nor does Beto see hers
    assert a.get(f"/api/juntos/persona/{ub}").status_code == 404 and b.get(f"/api/juntos/persona/{ua}").status_code == 404
    mia = next(x for x in ids_feed(a)["items"] if x["usuario_id"] == ua)
    assert mia["comentarios"] == 0 and mia["reacciones"] == {}                   # Beto's comment and reaction no longer count
    assert a.get("/api/juntos/comentarios", params={"dueno": ua, "clave": cl_a}).json()["n"] == 0
    assert a.get("/api/juntos/comentarios", params={"dueno": ub, "clave": cl_b}).status_code == 404
    assert b.get("/api/juntos/comentarios", params={"dueno": ua, "clave": cl_a}).status_code == 404
    assert b.post("/api/juntos/comentar", data={"csrf": tok_b, "dueno": ua, "clave": cl_a, "texto": "x"}).status_code == 404
    assert b.post("/api/juntos/reaccionar", data={"csrf": tok_b, "dueno": ua, "clave": cl_a, "emoji": "👏"}).status_code == 404
    desbloquear(a, ub)
    assert {x["usuario_id"] for x in ids_feed(a)["items"]} == {ua, ub}
    assert next(x for x in ids_feed(a)["items"] if x["usuario_id"] == ua)["comentarios"] == 1


# --- the group: faces, maps, news, totals ---

def test_grupo_caras_monitos_y_totales(web_ctx):
    m = Mundo(web_ctx)
    m.corre("Ana", 18, 5)
    m.corre("Beto", 18, 7)
    m.corre("Carla", 18, 3)
    ana, beto, carla = (m.ids[n] for n in ("Ana", "Beto", "Carla"))
    g = lambda cl: cl.get(f"/api/grupos/{m.gid}").json()   # noqa: E731
    antes = g(m.cl["Ana"])
    assert bloquear(m.cl["Ana"], beto).status_code == 200
    d = g(m.cl["Ana"])
    assert [x["usuario_id"] for x in d["miembros"]] == [ana, carla]
    assert [x["nombre"] for x in d["monitos"]] == ["Ana", "Carla"]
    assert d["total"] == antes["total"]                                    # group totals stay whole
    assert all(beto not in (n.get("usuario_id"), *i["usuario_ids"]) for n in d["novedades"] for i in d["insignias"] or [{"usuario_ids": []}])
    assert [x["nombre"] for x in g(m.cl["Beto"])["monitos"]] == ["Beto", "Carla"]   # symmetric
    assert [x["nombre"] for x in g(m.cl["Carla"])["monitos"]] == ["Ana", "Beto", "Carla"]   # a third person sees all
    # «Tus grupos» faces and the group-switcher faces
    lista = m.cl["Ana"].get("/api/grupos").json()[0]
    assert len(lista["cabezas"]) == 2 and len(lista["caras"]["caras"]) == 1
    assert len(m.cl["Carla"].get("/api/grupos").json()[0]["cabezas"]) == 3
    # the trip: the map names and runners hide Beto, but the km he ran still count
    m.elegir("progreso")
    m.corre("Beto", 21, 4)
    m.corre("Carla", 21, 6)
    v = m.cl["Ana"].get(f"/api/grupos/{m.gid}/viaje").json()
    assert [p["nombre"].split()[0] for p in v["personas"]] == ["Ana", "Carla"]
    assert v["otros"]["km"] == 4.0 and v["km"] == 10.0                     # his 4 km are anonymous gray, the total stays
    todos = m.cl["Carla"].get(f"/api/grupos/{m.gid}/viaje").json()
    assert [p["nombre"].split()[0] for p in todos["personas"]] == ["Ana", "Beto", "Carla"] and todos["km"] == 10.0
    # «Corren juntos» in Hoy
    with m.ctx.sesiones() as db:
        t = viaje_grupo.para_hoy(db, db.get(Usuario, ana), date(2026, 11, 25))
    assert len(t[0]["corredores"]) == 2 and t[0]["km"] == 10.0


def test_corridas_del_grupo_y_novedades(web_ctx, monkeypatch):
    m = Mundo(web_ctx)
    ana, beto = m.ids["Ana"], m.ids["Beto"]
    monkeypatch.setattr(feed.calculo, "calcular_base", falso_calcular({ana: [(1, act())], beto: [(1, act())]}))
    corridas = lambda: {x["usuario_id"] for x in m.cl["Ana"].get(f"/api/grupos/{m.gid}").json()["corridas"]["items"]}   # noqa: E731
    assert corridas() == {ana, beto}
    bloquear(m.cl["Ana"], beto)
    assert corridas() == {ana}


def test_chat_auto_avisos_de_quien_bloqueaste(web_ctx):
    m = Mundo(web_ctx)
    from web import chat as chat_mod
    with m.ctx.sesiones() as db:
        for uid, clave in ((m.ids["Beto"], "k1"), (m.ids["Carla"], "k2")):
            chat_mod.auto(db, uid, [m.gid], {"tipo": "semana"}, clave)
    n = lambda quien: [x["tipo"] for x in m.cl[quien].get(f"/api/grupos/{m.gid}/chat").json()["mensajes"]]   # noqa: E731
    assert n("Ana") == ["auto", "auto"]
    bloquear(m.cl["Ana"], m.ids["Beto"])
    assert n("Ana") == ["auto"] and n("Carla") == ["auto", "auto"]


# --- push ---

def test_push_nadie_bloqueado_recibe_avisos(web_ctx, monkeypatch):
    m = Mundo(web_ctx)
    for i, n in enumerate(m.ids):
        suscribir(web_ctx, m.ids[n], "abc"[i])
    a_quienes = lambda: sorted(e.endpoint[-1] for e in web_ctx.push_enviados)   # noqa: E731
    bloquear(m.cl["Carla"], m.ids["Ana"])
    escribe(m.cl["Ana"], m.gid, "hola a todos")
    assert a_quienes() == ["b"]            # Carla blocked Ana: no push to Carla
    web_ctx.push_enviados.clear()
    escribe(m.cl["Carla"], m.gid, "yo escribo")
    assert a_quienes() == ["b"]            # and none to Ana about Carla (the blocked person is not notified either)
    web_ctx.push_enviados.clear()
    # a mention of the blocker stays plain text and sends no «mention» push
    escribe(m.cl["Ana"], m.gid, f"@{{{m.ids['Carla']}}} hey")
    assert a_quienes() == ["b"]


# --- suspended account ---

def test_cuenta_suspendida_ve_su_pagina(web_ctx):
    from ayudas import codigo_de, crear_usuario
    crear_usuario(web_ctx, "s@x.com")
    with web_ctx.sesiones() as db:
        db.query(Usuario).filter_by(correo="s@x.com").one().suspendido = ahora()
        db.commit()
    cl = web_ctx.cliente()
    cl.post("/entrar", data={"csrf": csrf_de(cl.get("/entrar").text), "correo": "s@x.com"})
    r = cl.post("/entrar/codigo", data={"csrf": csrf_de(cl.get("/entrar").text), "correo": "s@x.com", "codigo": codigo_de(web_ctx)})
    assert r.status_code == 403 and "suspendida" in r.text and "location" not in r.headers
    assert cl.get("/").status_code in (200, 303) and auth.COOKIE_SESION not in cl.cookies


# --- account export and delete ---

def test_exportar_y_borrar_cuenta_incluye_bloqueos(web_ctx):
    a, b, c, gid = tres(web_ctx)
    ua, ub, uc = (uid_de(web_ctx, f"{x}@x.com") for x in "abc")
    bloquear(a, ub)
    with web_ctx.sesiones() as db:
        db.add(Bloqueo(bloqueador_id=ub, bloqueado_id=ua))   # and Beto blocked Ana
        db.commit()
        datos = cuenta.datos_de(db, db.get(Usuario, ua))
        assert [x["persona"] for x in datos["bloqueos.json"]] == [grupos.nombre_de(db.get(Usuario, ub))]
        cuenta.borrar_cuenta(db, db.get(Usuario, ua))
        db.commit()
        assert db.query(Bloqueo).count() == 0   # both directions are gone
