"""Chat del grupo (F2): permisos, pausa, automáticos, borrar, tope, paginación, sin leer, reacciones, silencio."""
from datetime import timedelta

from web import cuenta
from web.modelos import ChatLeido, ChatMensaje, ChatReaccion, MiembroGrupo, Usuario, ahora
from ayudas import post_grupos as post, tres, uid_de, liga


def enviar(cl, gid, texto="hola"):
    return post(cl, f"/api/grupos/{gid}/chat", texto=texto)


def leer(cl, gid, **q):
    r = cl.get(f"/api/grupos/{gid}/chat", params=q)
    assert r.status_code == 200
    return r.json()


def test_permisos(web_ctx):
    a, b, c, gid = tres(web_ctx)
    assert c.get(f"/api/grupos/{gid}/chat").status_code == 404
    assert enviar(c, gid).status_code == 404
    assert web_ctx.cliente().get(f"/api/grupos/{gid}/chat").status_code == 401
    assert leer(a, gid)["mensajes"] == []


def test_enviar_y_validar(web_ctx):
    a, b, c, gid = tres(web_ctx)
    assert enviar(a, gid, "   ").status_code == 400
    assert enviar(a, gid, "x" * 501).status_code == 400
    r = enviar(a, gid, "  hola  ")
    assert r.status_code == 200 and r.json()["texto"] == "hola" and r.json()["yo"] is True and r.json()["puede_borrar"]
    m = leer(b, gid)["mensajes"][0]
    assert m["yo"] is False and m["autor"]["id"] == uid_de(web_ctx, "a@x.com") and m["puede_borrar"] is False
    assert set(m) == {"id", "tipo", "yo", "autor", "texto", "borrado", "creado", "reacciones", "puede_borrar"}


def test_pausa_escribe_y_automatico_se_omite(web_ctx):
    a, b, c, gid = tres(web_ctx)
    ua, ub = uid_de(web_ctx, "a@x.com"), uid_de(web_ctx, "b@x.com")
    with web_ctx.sesiones() as db:
        db.add(ChatMensaje(grupo_id=gid, autor_id=ua, tipo="auto", dato={"tipo": "corrida", "km": 5.25}, clave="k1"))
        db.add(ChatMensaje(grupo_id=gid, autor_id=ub, tipo="auto", dato={"tipo": "caminata", "km": 3}, clave="k2"))
        db.add(ChatMensaje(grupo_id=gid, autor_id=None, tipo="auto", dato={"tipo": "ciudad", "lugar": "Mérida"}, clave="k3"))
        db.add(ChatMensaje(grupo_id=gid, autor_id=ub, tipo="auto", dato={"tipo": "raro"}, clave="k4"))
        db.commit()
    textos = lambda cl: [m["texto"] for m in leer(cl, gid)["mensajes"]]   # noqa: E731
    assert len(textos(a)) == 2   # the two activities of the day are ONE digest, plus the city line
    post(b, f"/grupos/{gid}/pausar", pausado="1")
    assert enviar(b, gid, "sigo aquí").status_code == 200   # en pausa sí escribe
    assert len(leer(b, gid)["mensajes"]) == 3               # sin el aviso de b, con su mensaje
    assert all("caminó" not in t for t in textos(a))
    with web_ctx.sesiones() as db:
        db.get(Usuario, ua).compartir_actividades = False
        db.commit()
    assert all("corrió" not in t for t in textos(a))


def test_borrar(web_ctx):
    a, b, c, gid = tres(web_ctx)          # a es admin
    mb = enviar(b, gid, "de b").json()["id"]
    ma = enviar(a, gid, "de a").json()["id"]
    assert post(b, f"/api/grupos/{gid}/chat/{ma}/borrar").status_code == 403
    assert post(b, f"/api/grupos/{gid}/chat/{mb}/borrar").status_code == 200
    r = {m["id"]: m for m in leer(a, gid)["mensajes"]}[mb]
    assert r["borrado"] and r["texto"] is None and r["autor"] is None
    mb2 = enviar(b, gid, "otro").json()["id"]
    assert post(a, f"/api/grupos/{gid}/chat/{mb2}/borrar").status_code == 200   # admin borra ajeno
    assert post(c, f"/api/grupos/{gid}/chat/{ma}/borrar").status_code == 404


def test_tope_por_minuto(web_ctx):
    a, b, c, gid = tres(web_ctx)
    for i in range(20):
        assert enviar(a, gid, f"m{i}").status_code == 200
    assert enviar(a, gid, "uno más").status_code == 429
    assert enviar(b, gid, "yo sí").status_code == 200


def test_paginacion(web_ctx):
    a, b, c, gid = tres(web_ctx)
    ua = uid_de(web_ctx, "a@x.com")
    with web_ctx.sesiones() as db:
        for i in range(60):
            db.add(ChatMensaje(grupo_id=gid, autor_id=ua, tipo="persona", texto=f"m{i}", creado=ahora() - timedelta(hours=1)))
        db.commit()
    p = leer(b, gid)
    assert [m["texto"] for m in p["mensajes"]][0] == "m10" and p["mensajes"][-1]["texto"] == "m59" and p["anteriores"] is True
    prim = p["mensajes"][0]["id"]
    v = leer(b, gid, antes=prim)
    assert len(v["mensajes"]) == 10 and v["mensajes"][0]["texto"] == "m0" and v["anteriores"] is False
    ultimo = p["mensajes"][-1]["id"]
    enviar(a, gid, "nuevo")
    n = leer(b, gid, despues=ultimo)
    assert [m["texto"] for m in n["mensajes"]] == ["nuevo"]
    assert leer(b, gid, despues=n["mensajes"][-1]["id"])["mensajes"] == []


def test_sin_leer(web_ctx):
    a, b, c, gid = tres(web_ctx)
    ua = uid_de(web_ctx, "a@x.com")
    enviar(a, gid, "uno")
    mid = enviar(a, gid, "dos").json()["id"]
    with web_ctx.sesiones() as db:
        db.add(ChatMensaje(grupo_id=gid, autor_id=ua, tipo="auto", dato={"tipo": "corrida", "km": 1}, clave="z"))
        db.commit()
    n = lambda cl: cl.get("/api/grupos").json()[0]["sin_leer"]   # noqa: E731
    assert n(b) == 2 and n(a) == 0          # lo propio y los automáticos no cuentan
    post(b, f"/api/grupos/{gid}/chat/leido", ultimo_id=mid - 1)
    assert n(b) == 1
    post(b, f"/api/grupos/{gid}/chat/leido", ultimo_id=1)   # nunca baja
    assert n(b) == 1
    post(b, f"/api/grupos/{gid}/chat/leido", ultimo_id=99999)
    assert n(b) == 0
    assert post(b, f"/api/grupos/{gid}/chat/leido", ultimo_id="x").status_code == 400


def test_get_marca_visto_y_reacciones(web_ctx):
    a, b, c, gid = tres(web_ctx)
    ub = uid_de(web_ctx, "b@x.com")
    mid = enviar(a, gid).json()["id"]
    assert leer(b, gid)["silenciado"] is False
    with web_ctx.sesiones() as db:
        assert db.query(ChatLeido).filter_by(grupo_id=gid, usuario_id=ub).one().visto is not None
    url = f"/api/grupos/{gid}/chat/{mid}/reaccion"
    assert post(b, url, emoji="🔥").json()["reacciones"] == [{"emoji": "🔥", "n": 1, "mia": True}]
    assert post(a, url, emoji="🔥").status_code == 400   # no se reacciona a lo propio
    assert post(c, url, emoji="🔥").status_code == 404
    assert post(b, url, emoji="💩").status_code == 400
    assert post(b, url, emoji="🔥").json()["reacciones"] == []


def test_silenciar(web_ctx):
    a, b, c, gid = tres(web_ctx)
    assert post(b, f"/api/grupos/{gid}/chat/silenciar", silenciado="1").json() == {"silenciado": True}
    assert leer(b, gid)["silenciado"] is True and leer(a, gid)["silenciado"] is False
    assert post(b, f"/api/grupos/{gid}/chat/silenciar", silenciado="0").json() == {"silenciado": False}


def test_salir_y_borrar_cuenta_y_grupo(web_ctx):
    a, b, c, gid = tres(web_ctx)
    ub = uid_de(web_ctx, "b@x.com")
    mb = enviar(b, gid, "adiós").json()["id"]
    enviar(a, gid, "de a")
    post(a, f"/api/grupos/{gid}/chat/{mb}/reaccion", emoji="👏")
    leer(b, gid)
    post(b, f"/grupos/{gid}/salir")
    with web_ctx.sesiones() as db:
        assert db.query(ChatLeido).filter_by(usuario_id=ub).count() == 0
    vistos = {m["id"]: m for m in leer(a, gid)["mensajes"]}
    assert vistos[mb]["texto"] == "adiós" and vistos[mb]["autor"]["id"] == ub     # se queda con su nombre
    assert b.get(f"/api/grupos/{gid}/chat").status_code == 404
    post(b, f"/grupos/unirse/{liga(a, gid)}")
    with web_ctx.sesiones() as db:
        cuenta.borrar_cuenta(db, db.get(Usuario, ub))
    with web_ctx.sesiones() as db:
        m = db.get(ChatMensaje, mb)
        assert m.borrado and m.texto is None and m.autor_id is None
        assert db.query(ChatReaccion).filter_by(usuario_id=ub).count() == 0
    # el grupo se borra con su chat
    post(a, f"/grupos/{gid}/salir")
    with web_ctx.sesiones() as db:
        assert db.query(ChatMensaje).filter_by(grupo_id=gid).count() == 0
        assert db.query(ChatReaccion).count() == 0 and db.query(MiembroGrupo).filter_by(grupo_id=gid).count() == 0


def test_descarga_incluye_chat(web_ctx):
    import json, zipfile, io
    a, b, c, gid = tres(web_ctx)
    enviar(a, gid, "para mi ZIP")
    with web_ctx.sesiones() as db:
        z = zipfile.ZipFile(io.BytesIO(cuenta.zip_de(db, db.get(Usuario, uid_de(web_ctx, "a@x.com")))))
    d = json.loads(z.read("chat.json"))
    assert d["mensajes"][0]["texto"] == "para mi ZIP" and d["mensajes"][0]["grupo"] == gid


def test_texto_auto():
    from web.chat import texto_auto
    assert texto_auto({"tipo": "corrida", "km": 5.2}, "es", "Ana") == "Ana corrió 5.2 km"
    assert texto_auto({"tipo": "ciudad", "lugar": "Mérida"}, "en").startswith("They passed")
    assert texto_auto({"tipo": "raro"}, "es", "Ana") is None and texto_auto({"tipo": "corrida", "km": 1}, "es") is None


def test_get_previa_no_cuenta_como_presencia(web_ctx):
    a, b, c, gid = tres(web_ctx)
    ub = uid_de(web_ctx, "b@x.com")
    enviar(a, gid)
    r = b.get(f"/api/grupos/{gid}/chat?previa=1").json()
    assert len(r["mensajes"]) == 1 and r["leido"] is None
    with web_ctx.sesiones() as db:
        fila = db.query(ChatLeido).filter_by(grupo_id=gid, usuario_id=ub).first()
        assert fila is None or fila.visto is None
    leer(b, gid)
    with web_ctx.sesiones() as db:
        assert db.query(ChatLeido).filter_by(grupo_id=gid, usuario_id=ub).one().visto is not None


def test_messages_come_ordered_by_time_even_when_a_line_was_written_later(web_ctx):
    """Simulation 3: «Sofía eligió la ruta» (written after the walks, but dated before them) showed last in «Hoy». Strictly by time."""
    a, b, c, gid = tres(web_ctx)
    ua = uid_de(web_ctx, "a@x.com")
    base = ahora().replace(microsecond=0)   # minutes apart, so the two lines share a day even just after midnight
    with web_ctx.sesiones() as db:
        db.add(ChatMensaje(grupo_id=gid, autor_id=ua, tipo="auto", dato={"tipo": "corrida", "km": 5}, clave="t1", creado=base - timedelta(minutes=2)))
        db.add(ChatMensaje(grupo_id=gid, autor_id=ua, tipo="auto", dato={"tipo": "caminata", "km": 3}, clave="t2", creado=base - timedelta(minutes=1)))
        db.add(ChatMensaje(grupo_id=gid, autor_id=None, tipo="auto", dato={"tipo": "ciudad", "lugar": "Mérida"}, clave="t3",
                           creado=base - timedelta(minutes=3)))
        db.commit()
    textos = [m["texto"] for m in leer(a, gid)["mensajes"]]
    assert "Mérida" in textos[0] and len(textos) == 2 and "3.0" in textos[1] and "8.0 km en total" in textos[1]


def test_juntar_actividades_one_digest_per_day_newest_first_and_last_in_order():
    from datetime import date
    from web import chat
    hoy = date(2026, 12, 24)
    it = lambda i, n, km, d, v="caminó": {"id": i, "nombre": n, "km": km, "dia": d, "texto": f"{n} {v} {km}"}   # noqa: E731
    items = [it(1, "Paty", 4.0, hoy), it(2, "Sofi", 7.2, hoy, "corrió"), it(3, "Chuy", 2.2, hoy), it(4, "Maru", 1.0, date(2026, 12, 23))]
    r = chat.juntar_actividades(items, "es", hoy)
    assert set(r) == {1, 2, 3}   # the lone line of another day stays as it is; the digest takes the place of the LAST line of today
    assert r[1] is None and r[2] is None
    assert r[3]["texto"] == "Chuy caminó 2.2 · hoy también Sofi y Paty · 13.4 km en total" and len(r[3]["detalle"]) == 3
    # a new activity rewrites it and the newest leads
    r2 = chat.juntar_actividades([*items, it(5, "Toño", 1.0, hoy)], "es", hoy)
    assert r2[3] is None and r2[5]["texto"].startswith("Toño caminó 1.0 · hoy también Chuy, Sofi y Paty") and "14.4 km en total" in r2[5]["texto"]
    antes = chat.juntar_actividades([it(1, "A", 1.0, date(2026, 12, 20)), it(2, "B", 2.0, date(2026, 12, 20))], "es", hoy)
    assert antes[2]["texto"] == "B caminó 2.0 · el 20 de diciembre también A · 3.0 km en total"
    assert chat.juntar_actividades([it(1, "A", 1.0, hoy), it(2, "A", 2.0, hoy)], "es", hoy)[2]["texto"] == "A caminó 2.0 · 3.0 km en total"
    assert chat.juntar_actividades([], "es", hoy) == {}


def test_the_digest_day_is_the_local_day_not_the_utc_date(web_ctx):
    from datetime import datetime
    a, b, c, gid = tres(web_ctx)
    ua, ub = uid_de(web_ctx, "a@x.com"), uid_de(web_ctx, "b@x.com")
    with web_ctx.sesiones() as db:   # 14:00 and 21:00 on the 24th in Mérida (UTC-6), but two different UTC dates
        db.add(ChatMensaje(grupo_id=gid, autor_id=ua, tipo="auto", dato={"tipo": "caminata", "km": 2}, clave="d1", creado=datetime(2026, 12, 24, 20, 0)))
        db.add(ChatMensaje(grupo_id=gid, autor_id=ub, tipo="auto", dato={"tipo": "caminata", "km": 3}, clave="d2", creado=datetime(2026, 12, 25, 3, 0)))
        db.commit()
    msgs = leer(a, gid)["mensajes"]
    assert len(msgs) == 1 and len(msgs[0]["detalle"]) == 2   # one digest for the day, not two lines


def test_rejoining_says_came_back_not_joined(web_ctx):
    from web.chat import texto_auto
    a, b, c, gid = tres(web_ctx)
    ub = uid_de(web_ctx, "b@x.com")
    post(b, f"/grupos/{gid}/salir")
    post(b, f"/grupos/unirse/{liga(a, gid)}")
    with web_ctx.sesiones() as db:
        tipos = [m.dato["tipo"] for m in db.query(ChatMensaje).filter_by(grupo_id=gid, autor_id=ub).order_by(ChatMensaje.id)]
    assert tipos[-2:] == ["salio", "volvio"]
    assert texto_auto({"tipo": "volvio"}, "es", "Beto") == "Beto volvió al grupo"
    assert texto_auto({"tipo": "volvio"}, "en", "Beto") == "Beto is back in the group"
    assert texto_auto({"tipo": "fijo", "vuelve": True}, "es", "Beto").startswith("Beto volvió")
    assert texto_auto({"tipo": "crece", "km": 40, "pp": 10, "vuelve": True}, "en", "Beto").startswith("Beto is back")


def test_renaming_writes_a_chat_line_and_confirms(web_ctx):
    from web.chat import texto_auto
    a, b, c, gid = tres(web_ctx)
    ua = uid_de(web_ctx, "a@x.com")
    r = post(a, f"/grupos/{gid}/nombre", nombre="Nuevo nombre")
    assert r.status_code in (200, 303)
    with web_ctx.sesiones() as db:
        m = db.query(ChatMensaje).filter_by(grupo_id=gid, autor_id=ua).order_by(ChatMensaje.id.desc()).first()
    assert m.dato["tipo"] == "renombro" and m.dato["nombre"] == "Nuevo nombre"
    assert texto_auto(m.dato, "es", "Ana") == "Ana cambió el nombre del grupo a «Nuevo nombre»"
    assert texto_auto(m.dato, "en", "Ana") == "Ana renamed the group to «Nuevo nombre»"
    assert "guardado" in a.get(f"/grupos/{gid}?guardado=1").text.lower() or "saved" in a.get(f"/grupos/{gid}?guardado=1").text.lower()


def test_group_page_make_admin_asks_first_and_buttons_name_the_person(web_ctx):
    a, b, c, gid = tres(web_ctx)
    html = a.get(f"/grupos/{gid}").text
    assert 'data-confirmar="¿Hacer administrador a' in html and "TAMBIÉN" in html
    assert 'aria-label="Hacer administrador a ' in html and 'aria-label="Quitar a ' in html
    assert 'class="fila-acc"' in html


def test_invalid_invitation_page_says_the_real_number_of_days(web_ctx):
    from web.grupos import DIAS_LIGA
    a, b, c, gid = tres(web_ctx)
    texto = c.get("/grupos/unirse/no-existe").text
    assert f"duran {DIAS_LIGA} días" in texto
