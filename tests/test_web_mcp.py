"""F6b: servidor MCP en /mcp (lecturas) y la cookie de regreso del consentimiento."""
import json

from web import oauth
from web.modelos import Coach, TokenOAuth
from ayudas import cuerpo, listo, llamar, rpc, token_para


def test_sin_token_o_token_malo_da_401_con_www_authenticate(web_ctx):
    uid, _ = listo(web_ctx, "a@x.com")
    with web_ctx.cliente() as cl:
        for tok in (None, "malo"):
            r = rpc(cl, tok, "tools/list")
            assert r.status_code == 401
            assert r.headers["www-authenticate"] == 'Bearer resource_metadata="https://ahilallevas.test/.well-known/oauth-protected-resource"'


def test_lecturas_propias_sin_serie_y_descripciones_en_espanol(web_ctx):
    uid, _ = listo(web_ctx, "a@x.com")
    tok = token_para(web_ctx, uid)
    with web_ctx.cliente() as cl:
        assert rpc(cl, tok, "tools/list", ruta="/mcp/").status_code == 200   # con diagonal también
        tools = cuerpo(rpc(cl, tok, "tools/list"))["result"]["tools"]
        nombres = {t["name"] for t in tools}
        assert nombres == {"resumen_hoy", "semana", "plan", "corridas_recientes", "progreso", "ver_ajustes", "historial", "mis_atletas"} | {"agregar_carrera", "agregar_evento", "editar_sesion", "repetir_semana", "registrar_inbody", "deshacer"}
        assert all("dolor" in t["description"] and "médico" in t["description"] for t in tools)
        for n in nombres - {"agregar_carrera", "agregar_evento", "editar_sesion", "repetir_semana", "registrar_inbody", "deshacer"}:
            err, txt = llamar(cl, tok, n)
            assert not err, (n, txt)
            assert '"serie"' not in txt
        err, txt = llamar(cl, tok, "semana")
        assert "sesiones_total" in txt


def test_el_token_de_a_no_lee_a_b_pero_el_coach_si_a_su_atleta(web_ctx):
    a, _ = listo(web_ctx, "a@x.com")
    b, _ = listo(web_ctx, "b@x.com")
    c, _ = listo(web_ctx, "c@x.com")
    with web_ctx.sesiones() as db:
        db.add(Coach(atleta_id=b, coach_id=c))
        db.commit()
    ta, tc = token_para(web_ctx, a), token_para(web_ctx, c)
    with web_ctx.cliente() as cl:
        for n in ("semana", "ver_ajustes", "historial", "resumen_hoy"):
            err, txt = llamar(cl, ta, n, atleta=b)
            assert err and "No tienes acceso" in txt
        err, txt = llamar(cl, tc, "semana", atleta=b)
        assert not err and '"serie"' not in txt
        err, txt = llamar(cl, tc, "semana", atleta=a)   # el coach de B no es coach de A
        assert err
        err, txt = llamar(cl, tc, "mis_atletas")
        assert [x["id"] for x in json.loads(txt)["atletas"]] == [b]
        err, txt = llamar(cl, ta, "mis_atletas")
        assert json.loads(txt)["atletas"] == []


def test_token_revocado_da_401(web_ctx):
    uid, _ = listo(web_ctx, "a@x.com")
    tok = token_para(web_ctx, uid)
    with web_ctx.sesiones() as db:
        db.query(TokenOAuth).delete()
        db.commit()
    with web_ctx.cliente() as cl:
        assert rpc(cl, tok, "tools/list").status_code == 401


def test_volver_seguro_solo_acepta_ruta_relativa_al_consentimiento():
    ok = "/oauth/autorizar?client_id=1&state=x"
    assert oauth.volver_seguro(ok) == ok
    for malo in ("", "/", "https://evil.com", "//evil.com", "/oauth/autorizar", "/oauth/autorizarx?a=1", "/otra?x=1",
                 "/oauth/autorizar?a=\\\\evil.com", "/oauth/autorizar?a=1\r\nSet-Cookie: x=1", "javascript:alert(1)"):
        assert oauth.volver_seguro(malo) == "/"


def test_liga_no_redirige_fuera_con_cookie_manipulada(web_ctx):
    from ayudas import csrf_de
    from web import auth
    from web.modelos import Usuario
    uid, _ = listo(web_ctx, "a@x.com")
    cl = web_ctx.cliente()
    for cookie in ("https://evil.com", "//evil.com/oauth/autorizar?x=1", "/oauth/autorizar?x=1"):
        with web_ctx.sesiones() as db:
            t = auth.crear_liga(db, db.get(Usuario, uid))
        cl.cookies.set("oauth_volver", cookie)
        csrf = csrf_de(cl.get(f"/entrar/liga/{t}").text)
        r = cl.post(f"/entrar/liga/{t}", data={"csrf": csrf})
        assert r.status_code == 303, r.text
        assert r.headers["location"] == ("/oauth/autorizar?x=1" if cookie.startswith("/oauth/") else "/")


def _vias(web_ctx, uid):
    from web.modelos import Cambio
    with web_ctx.sesiones() as db:
        return [(c.via, c.autor_id) for c in db.query(Cambio).filter(Cambio.atleta_id == uid).all()]


def test_escrituras_registran_via_ia_y_se_deshacen(web_ctx):
    from web.modelos import Ajustes
    uid, _ = listo(web_ctx, "a@x.com")
    tok = token_para(web_ctx, uid)
    with web_ctx.cliente() as cl:
        err, txt = llamar(cl, tok, "agregar_evento", tipo="viaje", desde="2026-12-01", hasta="2026-12-05")
        assert not err, txt
        r = json.loads(txt)
        assert "deshacer" in r["para_deshacer"]
        with web_ctx.sesiones() as db:
            ev = db.get(Ajustes, uid).config["corrida"]["eventos"]
            assert ev[-1]["modo"] == "igual"
        err, txt = llamar(cl, tok, "agregar_evento", tipo="viaje", desde="2026-12-10", hasta="2026-12-12", modo="pausa")
        assert not err, txt
        err, txt = llamar(cl, tok, "agregar_carrera", fecha="2027-01-10", nombre="10K", distancia_km=10)
        assert not err, txt
        err, txt = llamar(cl, tok, "registrar_inbody", fecha="2026-11-20", peso_kg=80, mme_kg=35, pgc=20, bascula="InBody 270")
        assert not err, txt
        err, txt = llamar(cl, tok, "repetir_semana")
        assert not err, txt
        err, txt = llamar(cl, tok, "agregar_evento", tipo="viaje", desde="2026-12-01", hasta=None)
        assert err and "regreso" in txt
        err, txt = llamar(cl, tok, "agregar_carrera", fecha="2020-01-01")
        assert err
        err, txt = llamar(cl, tok, "agregar_evento", tipo="viaje", desde="2026-12-20", hasta="2026-12-22")
        cid = json.loads(txt)["cambio_id"]
        err, txt = llamar(cl, tok, "deshacer", cambio_id=cid)
        assert not err, txt
    vias = _vias(web_ctx, uid)
    assert vias and all(v == ("ia", uid) for v in vias)
    with web_ctx.sesiones() as db:
        ev = db.get(Ajustes, uid).config["corrida"]["eventos"]
        assert not any(e["desde"] == "2026-12-20" for e in ev)


def test_ia_de_otro_no_escribe_y_coach_si(web_ctx):
    a, _ = listo(web_ctx, "a@x.com")
    b, _ = listo(web_ctx, "b@x.com")
    c, _ = listo(web_ctx, "c@x.com")
    with web_ctx.sesiones() as db:
        db.add(Coach(atleta_id=b, coach_id=c))
        db.commit()
    ta, tc = token_para(web_ctx, a), token_para(web_ctx, c)
    with web_ctx.cliente() as cl:
        err, txt = llamar(cl, ta, "agregar_carrera", fecha="2027-02-01", atleta=b)
        assert err and "No tienes acceso" in txt
        err, txt = llamar(cl, tc, "agregar_carrera", fecha="2027-02-01", atleta=b)
        assert not err, txt
        err, txt = llamar(cl, ta, "deshacer", cambio_id=json.loads(txt)["cambio_id"])
        assert err
    assert _vias(web_ctx, b) == [("ia", c)]


def test_conexiones_lista_revoca_y_el_token_revocado_da_401(web_ctx):
    from ayudas import csrf_de
    uid, cl = listo(web_ctx, "a@x.com")
    tok = token_para(web_ctx, uid)
    with web_ctx.sesiones() as db:
        from web.modelos import ClienteOAuth
        db.add(ClienteOAuth(client_id="c", nombre="Claude", redirect_uris=["https://claude.ai/cb"]))
        db.commit()
        tid = db.query(TokenOAuth).one().id
    r = cl.get("/conexiones")
    assert r.status_code == 200 and "Claude" in r.text and "Revocar" in r.text
    assert "/ayuda/conector" in r.text and "/mcp" in cl.get("/ayuda/conector").text
    r = cl.post(f"/conexiones/{tid}/revocar", data={"csrf": csrf_de(r.text)})
    assert r.status_code == 303
    with web_ctx.cliente() as c2:
        assert rpc(c2, tok, "tools/list").status_code == 401


def test_sin_plan_las_herramientas_de_plan_dan_rechazo_claro(web_ctx):
    from web.modelos import Usuario
    uid, _ = listo(web_ctx, "a@x.com")
    with web_ctx.sesiones() as db:
        db.get(Usuario, uid).sin_plan = True
        db.commit()
    tok = token_para(web_ctx, uid)
    with web_ctx.cliente() as cl:
        for herr, args in [("plan", {}), ("semana", {}), ("repetir_semana", {}),
                           ("agregar_evento", {"tipo": "viaje", "desde": "2026-12-01"})]:
            err, txt = llamar(cl, tok, herr, **args)
            assert err and "no tiene plan de running" in txt, (herr, txt)
        err, txt = llamar(cl, tok, "resumen_hoy")
        assert "no tiene plan de running" not in txt


def test_mcp_responde_json_directo_sin_dejar_la_conexion_abierta(web_ctx):
    """json_response: cada POST /mcp termina al contestar (no queda abierto como flujo de eventos; ahorra tiempo de Cloud Run)."""
    uid, _ = listo(web_ctx, "a@x.com")
    tok = token_para(web_ctx, uid)
    with web_ctx.cliente() as cl:
        r = rpc(cl, tok, "tools/list")
        assert r.status_code == 200 and r.headers["content-type"].startswith("application/json")


def test_registrar_inbody_conserva_lo_que_no_manda_y_guarda_la_masa_grasa(web_ctx):
    from web.modelos import InBody
    uid, _ = listo(web_ctx, "a@x.com")
    tok = token_para(web_ctx, uid)
    with web_ctx.cliente() as cl:
        err, txt = llamar(cl, tok, "registrar_inbody", fecha="2026-11-20", peso_kg=80, bascula="InBody 270")
        assert err and "masa muscular" in txt
        with web_ctx.sesiones() as db:
            db.add(InBody(usuario_id=uid, fecha="2026-11-20", valores={
                "fecha": "2026-11-20", "peso_kg": 81.0, "mme_kg": 35.0, "pgc": 20.0, "puntuacion": 78, "grasa_visceral": 7,
                "agua_l": 45.0, "composicion": {"agua_l": [45.0, 40.0, 48.0]}}))
            db.commit()
        err, txt = llamar(cl, tok, "registrar_inbody", fecha="2026-11-20", peso_kg=80.5, grasa_kg=16.1, bascula="InBody 270")
        assert not err, txt
        with web_ctx.sesiones() as db:
            v = db.query(InBody).filter_by(usuario_id=uid).one().valores
    assert v["peso_kg"] == 80.5 and v["masa_grasa_kg"] == 16.1 and v["mme_kg"] == 35.0 and v["pgc"] == 20.0
    assert v["puntuacion"] == 78 and v["grasa_visceral"] == 7 and v["agua_l"] == 45.0 and v["rangos"]["agua_l"] == [40.0, 48.0] and "composicion" not in v


def test_registrar_inbody_exige_la_bascula_y_la_guarda_limpia(web_ctx):
    from web.modelos import InBody
    uid, _ = listo(web_ctx, "a@x.com")
    tok = token_para(web_ctx, uid)
    datos = {"fecha": "2026-11-20", "peso_kg": 80, "mme_kg": 35, "pgc": 20}
    with web_ctx.cliente() as cl:
        for extra in ({}, {"bascula": ""}, {"bascula": " <> "}):
            err, txt = llamar(cl, tok, "registrar_inbody", **datos, **extra)
            assert err and "báscula" in txt and "InBody 270" in txt
        with web_ctx.sesiones() as db:
            assert db.query(InBody).filter_by(usuario_id=uid).count() == 0
        err, txt = llamar(cl, tok, "registrar_inbody", **datos, bascula="  Tanita <BC-418> ")
        assert not err, txt
    with web_ctx.sesiones() as db:
        assert db.query(InBody).filter_by(usuario_id=uid).one().valores["bascula"] == "Tanita BC-418"
