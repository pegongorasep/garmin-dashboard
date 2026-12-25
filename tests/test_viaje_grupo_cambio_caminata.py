"""Sim6 B6: a walking group that changes route can pick every route the chooser OFFERS (same country or another), and keeps its walking version."""
from ayudas import listo
from test_viaje_version import grupo_de, token


def _elegir_lo_ofrecido(cl, gid, pais_visto):
    d = cl.get(f"/api/grupos/{gid}/viaje", params={"pais": pais_visto} if pais_visto else {}).json()
    abiertas = [x for x in d["rutas"] if not x.get("locked") and x["id"] != (d["ruta"] or {}).get("id")]
    assert abiertas, d["rutas"]
    resultados = {}
    for x in abiertas[:4]:
        campos = {"csrf": token(cl), "pais": d["pais"]["id"], "ruta": x["base"] if d["puede_version"] and x.get("base") else x["id"]}
        if d["puede_version"]:
            campos["version"] = d["version"]
        r = cl.post(f"/api/grupos/{gid}/viaje/elegir", data=campos)
        resultados[x["id"]] = 200 if r.status_code == 200 else r.json()
    return resultados


def test_a_walking_group_can_change_to_any_offered_route_in_the_same_country(web_ctx):
    uid, cl = listo(web_ctx)
    gid = grupo_de(web_ctx, uid)
    assert cl.post(f"/api/grupos/{gid}/viaje/elegir", data={"csrf": token(cl), "pais": "yucatan", "ruta": "progreso", "version": "caminar"}).status_code == 200
    resultados = _elegir_lo_ofrecido(cl, gid, None)
    assert all(v == 200 for v in resultados.values()), resultados


def test_the_chooser_does_not_offer_a_change_to_another_country_while_a_route_is_in_progress(web_ctx):
    """Simulation 6: the admin of a walking group in its change window picked Keukenhof (Holanda) while on the Camino: 400, silence."""
    from sqlalchemy import update
    from web.modelos import ViajeTramo
    uid, cl = listo(web_ctx)
    gid = grupo_de(web_ctx, uid)
    assert cl.post(f"/api/grupos/{gid}/viaje/elegir", data={"csrf": token(cl), "pais": "yucatan", "ruta": "progreso", "version": "caminar"}).status_code == 200
    with web_ctx.sesiones() as db:
        db.execute(update(ViajeTramo).values(auto_inicio=True))   # started by the system: anyone may change it for a week
        db.commit()
    aqui = cl.get(f"/api/grupos/{gid}/viaje").json()
    assert aqui["cambio"] is True and aqui["puede_elegir"] is True
    otro = cl.get(f"/api/grupos/{gid}/viaje", params={"pais": "holanda"}).json()
    assert "cambio" not in otro   # the server refuses another country until the route is finished: no «Cambiar a esta» button there
    refused = cl.post(f"/api/grupos/{gid}/viaje/elegir", data={"csrf": token(cl), "pais": "holanda", "ruta": "keukenhof__caminata"})
    assert refused.status_code == 400


def test_a_refused_choice_shows_a_visible_message_next_to_the_button():
    from pathlib import Path
    js = (Path(__file__).resolve().parent.parent / "site" / "viaje.js").read_text(encoding="utf-8")
    assert js.count('e.status === 400 ? T("sitio.viaje.no_se_puede")') == 2 and js.count("aviso.scrollIntoView(") == 2


def test_after_an_arrival_another_country_opens_in_the_groups_last_version(web_ctx):
    """Simulation 6: a walking family finished its zone; the next zone opened preselected in «Corriendo» because the viewer is a runner."""
    from sqlalchemy import update
    from web.modelos import Viaje
    uid, cl = listo(web_ctx)
    gid = grupo_de(web_ctx, uid)
    assert cl.post(f"/api/grupos/{gid}/viaje/elegir", data={"csrf": token(cl), "pais": "yucatan", "ruta": "progreso", "version": "caminar"}).status_code == 200
    with web_ctx.sesiones() as db:
        db.execute(update(Viaje).where(Viaje.grupo_id == gid).values(ruta=None))   # arrived: no route under way, the tramos remain
        db.commit()
    assert cl.get(f"/api/grupos/{gid}/viaje", params={"pais": "holanda"}).json()["version"] == "caminar"
