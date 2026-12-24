"""docs/PLAN_LLEGADA.md L1: `llegada` in `ui.viaje` and `ui.viajes_grupo[i]` (the new arrival, its stamp and what it won)."""
from datetime import date, datetime, timezone


from dashboard import validar
from web import viaje_llegada
from web.modelos import Premio, Sello
from ayudas import listo
from test_web_viaje_grupo_hoy import con_grupo, corre
from test_web_viaje_hoy import empezar, garmin, viaje


def llegar(ctx, uid, cl, clave="a", dia="2026-11-27"):
    garmin(ctx, uid, clave, dia, 35)
    return viaje(cl)


def test_primera_llegada(web_ctx):
    uid, cl = listo(web_ctx)
    empezar(cl)
    assert "llegada" not in viaje(cl)   # en camino: nada
    v = llegar(web_ctx, uid, cl)
    ll = v["llegada"]
    assert v["estado"] == "llego"
    assert set(ll) == {"id", "ruta", "ruta_id", "sentido", "veces", "sello", "href_pasaporte", "premios"}
    assert (ll["id"], ll["ruta"], ll["ruta_id"], ll["sentido"], ll["veces"]) == ("p-progreso-ida-1", "Progreso", "progreso", "ida", 1)
    assert ll["href_pasaporte"] == "#viaje/mio/pasaporte"
    assert [q["clave"] for q in ll["premios"]] == ["abre_progreso"]   # the first arrival opens level 3 (levels 1 and 2 were open)
    assert ll["sello"]["hecho"] and ll["sello"]["ruta"] == "progreso" and ll["sello"]["fecha"] == "" and ll["sello"]["detalle"] == ""


def test_repetir_da_otro_id_con_veces_2(web_ctx):
    uid, cl = listo(web_ctx)
    empezar(cl)
    primera = llegar(web_ctx, uid, cl)["llegada"]
    empezar(cl)   # Progreso otra vez, desde hoy
    web_ctx.app.state.reloj = lambda: datetime(2026, 11, 28, 18, 0, tzinfo=timezone.utc)
    segunda = llegar(web_ctx, uid, cl, "b", "2026-11-28")["llegada"]
    assert (segunda["veces"], segunda["id"]) == (2, "p-progreso-ida-2") and segunda["id"] != primera["id"]
    assert segunda["sello"]["idas"] == 2


def test_llegada_solo_hoy_o_ayer_y_nunca_la_vieja(web_ctx):
    uid, cl = listo(web_ctx)
    empezar(cl)
    llegar(web_ctx, uid, cl)   # arrives on 2026-11-27
    web_ctx.app.state.reloj = lambda: datetime(2026, 11, 28, 18, 0, tzinfo=timezone.utc)   # the next day: still celebrated
    assert viaje(cl)["llegada"]["id"] == "p-progreso-ida-1"
    web_ctx.app.state.reloj = lambda: datetime(2026, 11, 29, 18, 0, tzinfo=timezone.utc)   # two days after: silent (a new phone shows nothing)
    assert "llegada" not in viaje(cl)
    web_ctx.app.state.reloj = lambda: datetime(2026, 12, 20, 18, 0, tzinfo=timezone.utc)
    assert "llegada" not in viaje(cl)


def test_es_reciente_es_hoy_o_ayer():
    from datetime import date
    from web import viaje_llegada
    hoy = date(2026, 12, 24)
    assert viaje_llegada.es_reciente(hoy, hoy) and viaje_llegada.es_reciente(date(2026, 12, 23), hoy)
    assert not viaje_llegada.es_reciente(date(2026, 12, 22), hoy) and not viaje_llegada.es_reciente(date(2026, 12, 25), hoy)


def test_premios_del_dia_de_la_llegada(web_ctx):
    uid, cl = listo(web_ctx)
    empezar(cl)
    with web_ctx.sesiones() as db:
        db.add_all([Premio(usuario_id=uid, zona="yucatan", clave="baile1", fecha=date(2026, 11, 27), avisado=True),
                    Premio(usuario_id=uid, zona="yucatan", clave="baile2", fecha=date(2026, 11, 20), avisado=True)])   # an old one stays out
        db.commit()
    ll = llegar(web_ctx, uid, cl)["llegada"]
    assert [(q["clave"], q["href"]) for q in ll["premios"]] == [("baile1", "#monito/yucatan"), ("abre_progreso", "#viaje/mio")]   # the prize, then what opened
    assert ll["premios"][0]["titulo"]


def test_de_grupo_y_quien_entro_a_medias(web_ctx):
    uid, cl = listo(web_ctx)
    gid = con_grupo(web_ctx, uid)
    corre(web_ctx, uid, 10)
    corre(web_ctx, uid, 30, "2026-11-24")
    d = cl.get("/data.json").json()
    assert validar.problemas(d) == []
    ll = d["ui"]["viajes_grupo"][0]["llegada"]
    assert ll["id"] == f"g{gid}-progreso-ida-1" and ll["sello"]["grupo"] is True
    with web_ctx.sesiones() as db:   # joined halfway: only the way back
        db.add(Sello(usuario_id=uid, pais="yucatan", ruta="izamal", clave=f"g{gid}", fecha=date(2026, 11, 24), idas=0, regresos=1, grupo_nombre="x"))
        db.commit()
        otra = viaje_llegada.de(db, uid, f"g{gid}", date(2026, 11, 25))
        assert (otra["sentido"], otra["veces"], otra["id"]) == ("regreso", 1, f"g{gid}-izamal-regreso-1")


def test_sello_de_paso_no_es_llegada(web_ctx):
    uid, _ = listo(web_ctx)
    with web_ctx.sesiones() as db:
        db.add(Sello(usuario_id=uid, pais="yucatan", ruta="progreso", clave="p", fecha=date(2026, 11, 24), de_paso=True))
        db.commit()
        assert viaje_llegada.de(db, uid, "p", date(2026, 11, 25)) is None


def test_a_group_arrival_is_not_celebrated_by_who_put_no_km(monkeypatch):
    from web import calculo
    monkeypatch.setattr(viaje_llegada, "de", lambda *a, **k: {"id": "x"})
    sin, con, propia = {"estado": "llego"}, {"estado": "llego", "mi_km": 3.0}, {"estado": "llego"}
    calculo._con_llegada(None, 1, "g7", date(2026, 11, 27), "es", sin)
    calculo._con_llegada(None, 1, "g7", date(2026, 11, 27), "es", con)
    calculo._con_llegada(None, 1, "p", date(2026, 11, 27), "es", propia)   # the personal trip has no «mi_km»
    assert "llegada" not in sin and con["llegada"] == {"id": "x"} and propia["llegada"] == {"id": "x"}
