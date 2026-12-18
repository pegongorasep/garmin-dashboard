"""F5a: dar y quitar acceso de coach."""
import re

from web import atleta as atleta_web, sitio as sitio_web
from web.modelos import Cambio, Coach
from ayudas import crudo, csrf_de, dar, listo


def test_sin_acceso_404_dar_ve_y_quitar_corta_con_sesion_abierta(web_ctx):
    uid_a, atleta = listo(web_ctx, "atleta@x.com")
    uid_c, coach = listo(web_ctx, "coach@x.com", con_plan=False)
    assert coach.get(f"/a/{uid_a}/ajustes").status_code == 404
    assert coach.get(f"/a/{uid_a}/data.json").status_code == 404
    r = dar(atleta, "Coach@X.com")
    assert r.status_code == 303 and r.headers["location"] == "/coach?ok=1"
    assert "coach@x.com" in atleta.get("/coach").text
    assert coach.get(f"/a/{uid_a}/ajustes").status_code == 200
    assert coach.get(f"/a/{uid_a}/data.json").status_code == 200
    with web_ctx.sesiones() as db:
        fila = db.query(Coach).one().id
    atleta.post(f"/coach/quitar/{fila}", data={"csrf": csrf_de(atleta.get("/coach").text)})
    for ruta in ("/ajustes", "/data.json", "/plan/acciones", "/historial", "/cuerpo"):   # misma sesión del coach, sin volver a entrar
        assert coach.get(f"/a/{uid_a}{ruta}").status_code == 404
    assert "coach@x.com" not in atleta.get("/coach").text


def test_no_puedes_ser_tu_propio_coach_ni_saber_si_existe_la_cuenta(web_ctx):
    uid, cl = listo(web_ctx, "yo@x.com")
    a = dar(cl, "yo@x.com")
    b = dar(cl, "nadie@x.com")
    assert a.status_code == b.status_code == 303 and a.headers["location"] == b.headers["location"] == "/coach?ok=1"
    with web_ctx.sesiones() as db:
        assert db.query(Coach).count() == 0


def test_quitar_exige_csrf_y_solo_tus_coaches(web_ctx):
    uid_a, atleta = listo(web_ctx, "a@x.com")
    uid_b, otro = listo(web_ctx, "b@x.com")
    uid_c, _ = listo(web_ctx, "c@x.com", con_plan=False)
    with web_ctx.sesiones() as db:
        db.add(Coach(atleta_id=uid_a, coach_id=uid_c))
        db.commit()
        fila = db.query(Coach).one().id
    assert otro.post(f"/coach/quitar/{fila}", data={"csrf": "malo"}).status_code == 403
    otro.post(f"/coach/quitar/{fila}", data={"csrf": csrf_de(otro.get("/coach").text)})
    with web_ctx.sesiones() as db:
        assert db.query(Coach).count() == 1   # b no puede quitar el coach de a


def test_f5b_coach_ve_y_edita_a_su_atleta_con_via_coach_y_aviso(web_ctx):
    from web.modelos import Cambio
    uid_a, atleta = listo(web_ctx, "atleta@x.com")
    uid_c, coach = listo(web_ctx, "coach@x.com", con_plan=False)
    uid_o, otro = listo(web_ctx, "otro@x.com")
    dar(atleta, "coach@x.com")
    pag = coach.get("/coach").text
    assert "Mis atletas" in pag and f"/a/{uid_a}/" in pag and "otro@x.com" not in pag
    assert coach.get(f"/a/{uid_o}/").status_code == 404 and coach.get(f"/a/{uid_o}/data.json").status_code == 404
    sitio = coach.get(f"/a/{uid_a}/")
    assert sitio.status_code == 200 and 'src="/app.js?v=' in sitio.text
    ui = coach.get(f"/a/{uid_a}/data.json").json()["ui"]
    assert all(a["url"].startswith(f"/a/{uid_a}/plan") for a in ui["plan_acciones"])
    assert all(v.startswith(f"/a/{uid_a}/plan/sesion/") for v in ui["editar_urls"].values())
    assert not any(m["url"] == "/coach" for m in ui["menu"])
    assert atleta.get("/data.json").json()["ui"]["plan_acciones"][0]["url"].startswith("/plan")
    # Barra de modo coach: solo en la vista del coach (nombre de la página de atletas, sin correo extra) y en sus páginas con /a/<id>.
    assert atleta.get("/data.json").json()["ui"]["coach"] is None and ui["coach"] == {"nombre": "atleta@x.com", "volver": "/coach"}
    assert 'class="barra-coach"' not in atleta.get("/ajustes").text and 'class="barra-coach"' not in coach.get("/coach").text
    for ruta in ("ajustes", "plan", "cuerpo", "historial"):
        assert 'class="barra-coach"' in coach.get(f"/a/{uid_a}/{ruta}", follow_redirects=True).text, ruta
    r = coach.get(f"/a/{uid_a}/plan/acciones")
    assert r.status_code == 200
    r = coach.post(f"/a/{uid_a}/plan/viaje", data={"csrf": csrf_de(r.text), "desde": "2027-03-01", "hasta": "2027-03-05"})
    with web_ctx.sesiones() as db:
        c = db.query(Cambio).filter(Cambio.atleta_id == uid_a).order_by(Cambio.id.desc()).first()
        assert c is not None and c.via == "coach" and c.autor_id == uid_c
    assert atleta.get("/data.json").json().get("avisos")


def test_a_sin_slash_redirige_y_el_coach_no_consume_avisos(web_ctx):
    uid_a, atleta = listo(web_ctx, "atleta@x.com")
    uid_c, coach = listo(web_ctx, "coach@x.com", con_plan=False)
    dar(atleta, "coach@x.com")
    r = coach.get(f"/a/{uid_a}")
    assert r.status_code == 308 and r.headers["location"] == f"/a/{uid_a}/"
    r = coach.get(f"/a/{uid_a}/plan/acciones")
    coach.post(f"/a/{uid_a}/plan/viaje", data={"csrf": csrf_de(r.text), "desde": "2027-03-01", "hasta": "2027-03-05"})
    assert not coach.get(f"/a/{uid_a}/data.json").json().get("avisos")   # oculto al coach
    coach.post(f"/a/{uid_a}/historial/visto", data={"csrf": csrf_de(coach.get(f"/a/{uid_a}/historial").text)})
    with web_ctx.sesiones() as db:
        assert db.query(Cambio).filter(Cambio.atleta_id == uid_a, Cambio.visto.is_(False)).count() == 1
    assert atleta.get("/data.json").json().get("avisos")   # sigue pendiente para el atleta


def _main(html: str) -> str:
    return re.search(r'<main id="app"[^>]*>', html).group(0)


def _coach_de(ctx):
    uid_a, atleta = listo(ctx, "atleta@x.com")
    uid_c, coach = listo(ctx, "coach@x.com")
    dar(atleta, "coach@x.com")
    return uid_a, atleta, uid_c, coach


def test_el_coach_repite_la_semana_desde_la_pagina_de_su_atleta(web_ctx):
    uid_a, atleta, uid_c, coach = _coach_de(web_ctx)
    pag = coach.get(f"/a/{uid_a}/")
    assert pag.headers["cache-control"] == "no-store"
    main = _main(pag.text)
    assert re.findall(r"data-[a-z-]+", main) == ["data-csrf"]   # nada de la cuenta propia: ni nombre, avisos, grupos o notificaciones
    token = main.split('data-csrf="')[1].split('"')[0]
    assert "data-csrf" not in _main(atleta.get(f"/a/{uid_a}/").text)   # uno mismo por /a/<id>/: como antes
    ui = coach.get(f"/a/{uid_a}/data.json").json()["ui"]
    assert ui["propuesta_url"] == f"/a/{uid_a}/plan/propuesta.json" and ui["retomar_url"] == f"/a/{uid_a}/plan/retomar"
    assert ui["carrera_url"] == f"/a/{uid_a}/actividad/carrera" and ui["retomar_opciones"]
    mio = crudo(web_ctx, uid_c)
    for accion, semana in (("repetir", None), ("retomar", 1)):
        j = coach.get(ui["propuesta_url"], params={"accion": accion, **({"semana": semana} if semana else {})}).json()
        assert j["aplicar"] == {"url": f"/a/{uid_a}/plan/{accion}", "semana": semana}
    antes = crudo(web_ctx, uid_a)
    r = coach.post(f"/a/{uid_a}/plan/repetir", data={"csrf": token}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == f"/a/{uid_a}/plan/acciones?ok=1"
    assert crudo(web_ctx, uid_a) != antes and crudo(web_ctx, uid_c) == mio
    with web_ctx.sesiones() as db:
        c = db.query(Cambio).one()
        assert (c.atleta_id, c.autor_id, c.via) == (uid_a, uid_c, "coach")


def test_coach_sin_permiso_de_edicion_no_ve_repetir_ni_recibe_token(web_ctx, monkeypatch):
    uid_a, _, _, coach = _coach_de(web_ctx)
    token = csrf_de(coach.get("/coach").text)
    for modulo in (sitio_web, atleta_web):
        monkeypatch.setattr(modulo, "puede_editar", lambda db, actor, atleta_id: False)
    assert "data-csrf" not in _main(coach.get(f"/a/{uid_a}/").text)
    ui = coach.get(f"/a/{uid_a}/data.json").json()["ui"]
    assert ui["propuesta_url"] is None and ui["retomar_url"] is None and ui["carrera_url"] is None and ui["retomar_opciones"] == []
    assert coach.get(f"/a/{uid_a}/plan/propuesta.json?accion=repetir").status_code == 404
    assert coach.post(f"/a/{uid_a}/plan/repetir", data={"csrf": token}).status_code == 404


def test_todas_las_rutas_de_a_id_son_404_para_quien_no_es_coach(web_ctx):
    uid_a, _ = listo(web_ctx, "atleta@x.com")
    _, otro = listo(web_ctx, "otro@x.com")
    token = csrf_de(otro.get("/coach").text)
    rutas = [(m, r) for r, ops in web_ctx.app.openapi()["paths"].items() for m in ops
             if r.startswith("/a/{atleta_id}/") and "/i18n/" not in r]   # los textos son públicos
    assert {("post", "/a/{atleta_id}/plan/repetir"), ("post", "/a/{atleta_id}/plan/retomar"),
            ("get", "/a/{atleta_id}/plan/propuesta.json"), ("post", "/a/{atleta_id}/actividad/carrera")} <= set(rutas)
    for metodo, ruta in rutas:
        url = re.sub(r"\{fecha\}", "2026-11-01", ruta.replace("{atleta_id}", str(uid_a)))
        url = re.sub(r"\{[a-z_]+\}", "1", url)
        r = otro.request(metodo.upper(), url, data={"csrf": token} if metodo == "post" else None, follow_redirects=False)
        assert r.status_code == 404, (metodo, ruta, r.status_code)
    with web_ctx.sesiones() as db:
        assert db.query(Cambio).count() == 0
