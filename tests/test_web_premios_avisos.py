"""Dances B7: prize notices in the group chat, the own globito and the gold zone stamp in the passport."""
from datetime import date, timedelta

import sqlalchemy as sa

from ayudas import listo
from test_web_premios import HOY, corre, grupo, llega, usuario
from web import chat, premios
from web.modelos import ChatMensaje, MiembroGrupo, Premio, Sello, Usuario


def avisos_de(db, uid):
    return sorted(m.clave for m in db.scalars(sa.select(ChatMensaje).where(ChatMensaje.autor_id == uid, ChatMensaje.clave.like("%:premio:%"))))


def mundo(db):
    """Ana and Beto in a group on Cancún; both already revised once (so later prizes are not silent). The group arrives at Cancún (stamp for both): baile1 for both."""
    ana, beto = usuario(db, "Ana"), usuario(db, "Beto")
    premios.revisar(db, ana, HOY)
    premios.revisar(db, beto, HOY)
    g, _ = grupo(db, [ana, beto], "yucatan", "cancun", date(2026, 11, 1))
    corre(db, ana, "2026-11-05", 40)
    for u in (ana, beto):
        llega(db, u, "cancun", clave=f"g{g.id}")
    return ana, beto, g


def test_every_new_prize_writes_one_notice_and_never_repeats(web_ctx):
    with web_ctx.sesiones() as db:
        ana, beto, _ = mundo(db)
        premios.revisar_tras_actividad(db, ana, HOY)
        assert avisos_de(db, ana) == [f"u{ana}:premio:yucatan:baile1"]
        assert avisos_de(db, beto) == [f"u{beto}:premio:yucatan:baile1"]   # the group's arrival counts for Beto too
        assert all(p.avisado for p in db.scalars(sa.select(Premio)))
        premios.revisar_tras_actividad(db, ana, HOY)
        assert len(avisos_de(db, ana)) == 1
        m = db.scalar(sa.select(ChatMensaje).where(ChatMensaje.autor_id == ana))
        assert m.dato == {"tipo": "premio", "zona": "yucatan", "clave": "baile1", "url": f"/#juntos/persona/{ana}"}
        assert chat.texto_auto(m.dato, "es", "Ana") == "Ana ganó un baile nuevo: Jarana 1"
        assert chat.texto_auto(m.dato, "en", "Ana") == "Ana won a new dance: Jarana 1"


def test_pet_and_gold_texts_and_junk_data():
    assert chat.texto_auto({"tipo": "premio", "zona": "yucatan", "clave": "mascota"}, "es", "Ana") == "Ana ganó su mascota de Yucatán"
    assert chat.texto_auto({"tipo": "premio", "zona": "yucatan", "clave": "oro"}, "es", "Ana") == "Ana ganó el sello de oro de Yucatán"
    assert chat.texto_auto({"tipo": "premio", "zona": "marte", "clave": "oro"}, "es", "Ana") is None
    assert chat.texto_auto({"tipo": "premio", "zona": "yucatan", "clave": "x"}, "es", "Ana") is None
    assert chat.texto_auto({"tipo": "premio", "zona": "yucatan", "clave": "oro"}, "es", None) is None


def test_silent_backfill_never_notifies(web_ctx):
    with web_ctx.sesiones() as db:
        ana = usuario(db)
        grupo(db, [ana, usuario(db, "Beto")], "yucatan", "cancun", date(2026, 11, 1))
        for r in ("progreso", "izamal", "chichen", "campeche"):
            llega(db, ana, r)
        premios.revisar_tras_actividad(db, ana, HOY)   # first revision: everything already won is silent
        assert db.scalar(sa.select(sa.func.count()).select_from(ChatMensaje)) == 0
        assert db.scalar(sa.select(sa.func.count()).select_from(Premio).where(Premio.avisado.is_(False))) == 0


def test_paused_group_and_not_sharing_get_nothing_but_the_prize_is_marked(web_ctx):
    with web_ctx.sesiones() as db:
        ana, beto, _ = mundo(db)
        db.execute(sa.update(MiembroGrupo).where(MiembroGrupo.usuario_id == ana).values(pausado=True))
        db.get(Usuario, beto).compartir_actividades = False
        db.commit()
        premios.revisar_tras_actividad(db, ana, HOY)
        assert avisos_de(db, ana) == [] and avisos_de(db, beto) == []
        assert premios.ganados_de(db, ana, "yucatan")["baile1"].avisado and premios.ganados_de(db, beto, "yucatan")["baile1"].avisado


def test_a_failure_while_noticing_does_not_raise(web_ctx, monkeypatch):
    with web_ctx.sesiones() as db:
        ana, _, _ = mundo(db)
        monkeypatch.setattr(chat, "auto", lambda *a: 1 / 0)
        premios.revisar_tras_actividad(db, ana, HOY)   # logs, does not raise
        assert premios.avisar(db, ana) == 0


def test_globito_is_new_for_two_days_never_for_the_backfill(web_ctx):
    with web_ctx.sesiones() as db:
        ana = usuario(db)
        llega(db, ana, "progreso")
        premios.revisar(db, ana, HOY)   # silent backfill: no globito
        assert premios.globito(db, ana, HOY, "es") is None
        later = date(2026, 12, 3)
        llega(db, ana, "izamal", fecha=later)   # a prize is dated the day it was earned
        premios.revisar(db, ana, later)
        g = premios.globito(db, ana, later, "es")
        assert g["zona"] == "yucatan" and g["cosa"].startswith("premio_yucatan_") and g["titulo"]
        assert premios.globito(db, ana, date(2026, 12, 4), "es") is not None and premios.globito(db, ana, date(2026, 12, 5), "es") is None
        assert "Jarana" in premios.globito(db, ana, later, "es")["titulo"] or "mascota" in premios.globito(db, ana, later, "es")["titulo"]


def test_globito_texts(web_ctx):
    with web_ctx.sesiones() as db:
        ana = usuario(db)
        premios.revisar(db, ana, HOY)
        day = date(2026, 12, 3)
        db.add(Premio(usuario_id=ana, zona="yucatan", clave="baile2", fecha=day, avisado=True))
        db.commit()
        assert premios.globito(db, ana, day, "es")["titulo"] == "¡Nuevo baile: Jarana 2!"
        db.add(Premio(usuario_id=ana, zona="yucatan", clave="mascota", fecha=day, avisado=True))
        db.commit()
        g = premios.globito(db, ana, day, "es")
        assert g["titulo"] == "¡Ganaste tu mascota de Yucatán!" and g["dato"] == "Elige en Mi monito"
        db.add(Premio(usuario_id=ana, zona="yucatan", clave="oro", fecha=day, avisado=True))
        db.commit()
        assert premios.globito(db, ana, day, "es")["titulo"] == "¡Sello de oro de Yucatán!"


def test_hoy_card_brings_the_prize_globito_in_place_of_the_new_thing(web_ctx):
    uid, cl = listo(web_ctx)
    token = cl.get("/").text.split('data-csrf="')[1].split('"')[0]
    assert cl.post("/api/viaje/elegir", data={"csrf": token, "pais": "yucatan", "ruta": "progreso"}).status_code == 200
    with web_ctx.sesiones() as db:
        hoy = web_ctx.app.state.reloj().date()
        premios.revisar(db, uid, hoy - timedelta(days=9))   # the «first revision» mark, long before
        db.add(Premio(usuario_id=uid, zona="yucatan", clave="baile1", fecha=hoy, avisado=True))
        db.commit()
    v = cl.get("/data.json").json()["ui"]["viaje"]
    assert v["estado"] == "en_camino" and v["paso"]["zona"] == "yucatan" and v["paso"]["titulo"] == "¡Nuevo baile: Jarana 1!"


def test_passport_has_a_gold_zone_stamp_pending_then_gold(web_ctx):
    uid, cl = listo(web_ctx)
    hojas = cl.get("/api/viaje").json()["pasaporte"]["hojas"]
    assert [h["oro"]["hecho"] for h in hojas] == [False] * 3 and hojas[0]["oro"]["estado"] == "candado" and "Yucatán" in hojas[0]["oro"]["nombre"]
    with web_ctx.sesiones() as db:
        db.add(Premio(usuario_id=uid, zona="yucatan", clave="oro", fecha=HOY, avisado=True))
        db.commit()
    p = cl.get("/api/viaje").json()["pasaporte"]
    oro = p["hojas"][0]["oro"]
    assert oro["hecho"] and oro["dorado"] and oro["zona_oro"] and oro["id"] == "yucatan/oro/z" and not p["hojas"][1]["oro"]["hecho"]
    assert p["total"] == 0 and oro["id"] not in p["orden"]   # it is not a route stamp


def test_recientes_lists_only_today_and_yesterday_in_priority_order(web_ctx):
    """A new phone or a person away for weeks must never hear about old prizes: only today and yesterday count."""
    with web_ctx.sesiones() as db:
        ana = usuario(db)
        premios.revisar(db, ana, HOY)   # silent backfill
        assert premios.recientes(db, ana, HOY, "es") == []
        day = date(2026, 12, 3)
        for clave in ("baile2", "mascota", "oro"):
            db.add(Premio(usuario_id=ana, zona="yucatan", clave=clave, fecha=day, avisado=True))
        db.commit()
        later = day + timedelta(days=1)   # yesterday still counts
        lista = premios.recientes(db, ana, later, "es")
        assert [p["cosa"] for p in lista] == ["premio_yucatan_oro", "premio_yucatan_mascota", "premio_yucatan_baile2"]
        assert all(p["titulo"] and p["zona"] == "yucatan" for p in lista)
        assert premios.recientes(db, ana, day + timedelta(days=2), "es") == []   # two days later: silent
        assert premios.recientes(db, ana, day + timedelta(days=20), "es") == []   # a month-old pile never shows up on a new phone


def test_la_mas_nueva_keeps_at_most_one():
    from web import viaje_estado
    assert viaje_estado.la_mas_nueva([]) == []
    assert viaje_estado.la_mas_nueva([{"cosa": "a"}, {"cosa": "b"}]) == [{"cosa": "a"}]


def test_novedades_cosas_lists_garments_crossed_yesterday_not_older(web_ctx):
    from web import viaje_estado
    with web_ctx.sesiones() as db:
        ana = usuario(db)
        from web.modelos import PasoLugar
        db.add(PasoLugar(usuario_id=ana, pais="yucatan", ruta="cancun", clave="p", lugar="izamal", fecha=date(2026, 12, 10)))
        db.commit()
        cosas = viaje_estado.cosas_nuevas(db, ana, date(2026, 12, 11), "es")
        assert [c["zona"] for c in cosas] == ["yucatan"] and cosas[0]["cosa"] and cosas[0]["nombre"]
        assert viaje_estado.cosas_nuevas(db, ana, date(2026, 12, 12), "es") == []
        assert viaje_estado.cosas_nuevas(db, ana, date(2027, 3, 1), "es") == []


def test_data_json_carries_novedades_and_pendiente_and_passes_the_whitelist(web_ctx):
    uid, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:
        hoy = web_ctx.app.state.reloj().date()
        premios.revisar(db, uid, hoy - timedelta(days=40))   # the first-revision mark, long before
        for clave in ("baile1", "mascota"):
            db.add(Premio(usuario_id=uid, zona="yucatan", clave=clave, fecha=hoy - timedelta(days=1), avisado=True))
        db.commit()
    ui = cl.get("/data.json").json()["ui"]
    assert [n["cosa"] for n in ui["novedades"]] == ["premio_yucatan_mascota"]   # two won yesterday: only the most important one
    assert ui["pendiente"]["tipo"] == "mascota" and ui["pendiente"]["href"] == "#monito/yucatan"


def test_novedades_say_the_day_they_were_earned_and_more_than_five_become_one_summary(web_ctx):
    """Simulation 2: things won while away were presented as today's; a long absence must not queue a dozen cards."""
    from web import viaje_estado
    from web.modelos import PasoLugar
    from dashboard import validar
    with web_ctx.sesiones() as db:
        ana = usuario(db)
        db.add(PasoLugar(usuario_id=ana, pais="yucatan", ruta="cancun", clave="p", lugar="izamal", fecha=date(2026, 12, 10)))
        db.commit()
        cosa = viaje_estado.cosas_nuevas(db, ana, date(2026, 12, 11), "es")[0]
        assert cosa["cuando"] == "el 10 de diciembre"
        assert "cuando" not in viaje_estado.cosas_nuevas(db, ana, date(2026, 12, 10), "es")[0]   # earned today: nothing to say
        assert viaje_estado.cosas_nuevas(db, ana, date(2026, 12, 11), "en")[0]["cuando"] == "on December 10"
    siete = [{"cosa": f"cosa_{'abcdefg'[i]}", "nombre": f"N{i}", "dato": "d", "zona": "yucatan", "cuando": "el 3 de enero"} for i in range(7)]
    assert viaje_estado.resumir_novedades(siete[:5], "es") == siete[:5]
    uno = viaje_estado.resumir_novedades(siete, "es")
    assert len(uno) == 1 and uno[0]["nombre"] == "Ganaste 7 cosas mientras no estabas" and len(uno[0]["lista"]) == 7
    assert uno[0]["lista"][0] == "N0 · el 3 de enero" and uno[0]["cosas"][0] == "cosa_a"
    assert validar._novedad_vale(uno[0]) and validar._novedad_vale(siete[0])


def test_away_summary_lists_at_most_six_lines_and_says_how_many_more():
    from web import viaje_estado
    doce = [{"cosa": f"c{i}", "nombre": f"Thing {i}", "cuando": "el 1 de marzo", "zona": "yucatan"} for i in range(12)]
    uno = viaje_estado.resumir_novedades(doce, "es")[0]
    assert len(uno["lista"]) == 7
    assert uno["lista"][-1] == "y 6 más"
    assert len(uno["cosas"]) == 12
    siete = viaje_estado.resumir_novedades(doce[:7], "es")[0]
    assert len(siete["lista"]) == 7 and siete["lista"][-1].startswith("Thing 6")


def test_a_member_with_zero_km_is_not_in_the_everyone_line(web_ctx):
    with web_ctx.sesiones() as db:
        ana, beto, g = mundo(db)   # only Ana ran
        premios.revisar_tras_actividad(db, ana, HOY)
        filas = list(db.scalars(sa.select(ChatMensaje).where(ChatMensaje.clave.like("%:premio:yucatan:baile1")).order_by(ChatMensaje.id)))
        textos = chat.juntar_bailes(db, g.id, filas, "es", {ana, beto})
        assert textos == {next(f.id for f in filas if f.autor_id == beto): None}   # Beto's line hidden, nobody gets «Todos»


def test_a_member_whose_dance_came_from_another_group_is_not_in_the_everyone_line(web_ctx):
    with web_ctx.sesiones() as db:
        ana, beto, g = mundo(db)
        corre(db, beto, "2026-11-06", 5)
        llega(db, beto, "izamal", clave="g999")   # Beto's first point was in another group, earlier
        db.execute(sa.update(Sello).where(Sello.usuario_id == beto, Sello.clave == "g999").values(fecha=date(2026, 10, 1)))
        premios.revisar_tras_actividad(db, ana, HOY)
        filas = list(db.scalars(sa.select(ChatMensaje).where(ChatMensaje.clave.like("%:premio:yucatan:baile1")).order_by(ChatMensaje.id)))
        textos = chat.juntar_bailes(db, g.id, filas, "es", {ana, beto})
        assert "Todos ganaron un baile nuevo: Jarana 1" not in textos.values()


def test_every_member_winning_the_same_dance_is_one_line(web_ctx):
    with web_ctx.sesiones() as db:
        ana, beto, g = mundo(db)
        corre(db, beto, "2026-11-06", 5)   # both put km in
        premios.revisar_tras_actividad(db, ana, HOY)
        filas = list(db.scalars(sa.select(ChatMensaje).where(ChatMensaje.clave.like("%:premio:yucatan:baile1")).order_by(ChatMensaje.id)))
        assert len(filas) == 2
        todos = {ana, beto}
        textos = chat.juntar_bailes(db, g.id, filas, "es", todos)
        assert textos == {filas[0].id: None, filas[1].id: "Todos ganaron un baile nuevo: Jarana 1"}
        assert chat.juntar_bailes(db, g.id, filas, "en", todos)[filas[1].id] == "Everyone won a new dance: Jarana 1"
        assert chat.juntar_bailes(db, g.id, filas[:1], "es", todos) == {}   # one of two: that person's own line


def test_a_prize_earned_through_one_group_is_announced_only_in_that_group(web_ctx):
    """Sim6 B4: Ana is in two groups; the baile came from group one's arrival, so group two's chat must not hear about it."""
    with web_ctx.sesiones() as db:
        ana, beto, g1 = mundo(db)
        g2, _ = grupo(db, [ana], "yucatan", "izamal", date(2026, 11, 1))
        premios.revisar_tras_actividad(db, ana, HOY)
        donde = {m.grupo_id for m in db.scalars(sa.select(ChatMensaje).where(ChatMensaje.autor_id == ana, ChatMensaje.clave.like("%:premio:%")))}
        assert donde == {g1.id}


def test_a_purely_personal_prize_is_announced_in_no_chat(web_ctx):
    with web_ctx.sesiones() as db:
        ana = usuario(db, "Ana")
        premios.revisar(db, ana, HOY)
        grupo(db, [ana, usuario(db, "Beto")], "yucatan", "izamal", date(2026, 11, 1))
        llega(db, ana, "cancun", clave="p")   # her own trip gives the first dance
        premios.revisar_tras_actividad(db, ana, HOY)
        assert premios.ganados_de(db, ana, "yucatan")["baile1"].avisado
        assert avisos_de(db, ana) == []
