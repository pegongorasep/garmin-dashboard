"""R5 (docs/PLAN_RUTAS_CAMINATA.md): the walking version in the web: `version=correr|caminar` on the two «elegir» routes, the payloads
(real km, line «<ruta> · versión caminata», both lengths per route) and the passport."""
from web.modelos import ViajeTramo
import viaje as datos_viaje
from dashboard import validar
from web.modelos import Grupo, MiembroGrupo
from ayudas import listo
from test_web_viaje import corrida, token
from test_web_viaje_grupo_hoy import con_grupo, corre
from test_web_viaje_hoy import empezar, garmin, viaje as hoy_viaje

SUF = datos_viaje.SUFIJO_CAMINATA


def post(cl, ruta, **extra):
    return cl.post("/api/viaje/elegir", data={"csrf": token(cl), "pais": "yucatan", "ruta": ruta, **extra})


def test_start_walking_from_the_base_id_and_the_walking_id(web_ctx):
    uid, cl = listo(web_ctx)
    r = post(cl, "progreso", version="caminar")
    assert r.status_code == 200
    d = r.json()
    assert d["estado"] == "en_camino" and d["version"] == "caminar" and d["puede_version"] is False
    assert d["ruta"]["id"] == "progreso" + SUF and d["ruta"]["caminata"] is True and d["ruta"]["base"] == "progreso"
    assert d["ruta"]["km"] == datos_viaje.ruta_de("yucatan", "progreso" + SUF)["km"] < datos_viaje.ruta_de("yucatan", "progreso")["km"]
    # the screen shows the walking km and the discreet line, never the running ones
    propia = next(x for x in d["rutas"] if x["id"] == d["ruta"]["id"])
    assert propia["vista"]["version"] == "Progreso · versión caminata" and f"de {d['ruta']['km']:g} km" in propia["vista"]["resumen"]
    assert all(x["id"].endswith(SUF) and x["version"] == "caminar" for x in d["rutas"])
    assert post(cl, "izamal" + SUF).json()["version"] == "caminar"   # the walking id alone also means walking


def test_running_is_the_default_and_rows_carry_both_lengths(web_ctx):
    uid, cl = listo(web_ctx)
    d = cl.get("/api/viaje").json()
    assert d["version"] == "correr" and d["puede_version"] is True
    for x in d["rutas"]:
        a, b = x["versiones"]["correr"], x["versiones"]["caminar"]
        assert x["id"] == x["base"] and a["km"] == x["km"] and 0 < b["km"] < a["km"] and a["etiqueta"] == "" and "versión caminata" in b["etiqueta"]
        assert f"{b['km']:g} km" in b["linea"] and b["resumen"] == f"0 de {b['km']:g} km"
    assert post(cl, "progreso").json()["ruta"]["id"] == "progreso" and "version" not in cl.get("/api/viaje").json()["rutas"][0]["vista"]


def test_the_other_version_comes_as_a_whole_row_for_the_map(web_ctx):
    uid, cl = listo(web_ctx)
    for x in cl.get("/api/viaje").json()["rutas"]:
        fila = x["versiones"]["caminar"]["fila"]
        assert fila["id"] == x["id"] + SUF and fila["km"] == x["versiones"]["caminar"]["km"] < x["km"]
        assert fila["paradas"] and fila["paradas"][-1]["km"] == fila["km"] and fila["vista"]["km"] == 0
        assert fila["vista"]["version"] and "pos" in fila["vista"] and "fila" not in x["versiones"]["correr"]


def test_the_version_is_chosen_at_the_start_and_not_switched_on_the_way(web_ctx):
    uid, cl = listo(web_ctx)
    assert post(cl, "progreso", version="otra").status_code == 400
    assert post(cl, "progreso", version="caminar").status_code == 200
    r = post(cl, "progreso", version="correr")
    assert r.status_code == 400 and r.json() == {"error": "version"}
    assert post(cl, "izamal").status_code == 400   # another route in the other version: same rule
    assert post(cl, "izamal", version="caminar").status_code == 200   # changing route in the same version is fine
    cl.post("/api/viaje/abandonar", data={"csrf": token(cl), "ruta": "izamal" + SUF})
    d = post(cl, "progreso", version="correr").json()   # abandoned: starting again in the other version works
    assert d["ruta"]["id"] == "progreso" and d["version"] == "correr"


def test_walking_hoy_card_shows_walking_km_and_the_line(web_ctx):
    uid, cl = listo(web_ctx)
    empezar(cl, "progreso" + SUF)
    garmin(web_ctx, uid, "w", "2026-11-26", 2)
    t = hoy_viaje(cl)
    total = datos_viaje.ruta_de("yucatan", "progreso" + SUF)["km"]
    assert t["total"] == total and t["version"] == "Progreso · versión caminata" and t["ruta_id"] == "progreso" + SUF


def test_group_hoy_card_shows_walking_km_and_the_line(web_ctx):
    uid, cl = listo(web_ctx)
    gid = con_grupo(web_ctx, uid, ruta="progreso" + SUF)
    corre(web_ctx, uid, 2)
    d = cl.get("/data.json").json()
    assert validar.problemas(d) == []
    t = next(x for x in d["ui"]["viajes_grupo"] if x["grupo_id"] == gid)
    assert t["ruta_id"] == "progreso" + SUF and t["total"] == datos_viaje.ruta_de("yucatan", "progreso" + SUF)["km"]
    assert t["version"] == "Progreso · versión caminata"


def test_data_json_whitelist_rejects_a_version_on_a_running_card():
    carta = {"estado": "llego", "ruta_id": "progreso", "ruta": "Progreso", "sentido": "ida", "km": 5.0, "total": 5.0, "lugares": [], "foto": None,
             "version": "Progreso · versión caminata"}
    assert not validar._version_vale(carta)
    assert validar._version_vale({**carta, "ruta_id": "progreso" + SUF}) and validar._version_vale({k: x for k, x in carta.items() if k != "version"})


def test_passport_walking_stamp_has_its_own_mark_and_counts_once(web_ctx):
    uid, cl = listo(web_ctx)
    base = datos_viaje.ruta_de("yucatan", "progreso" + SUF)
    post(cl, "progreso", version="caminar")
    corrida(web_ctx, uid, "a", "2026-11-25", base["km"] + 1)
    d = cl.get("/api/viaje").json()
    hoja = next(h for h in d["pasaporte"]["hojas"] if h["pais"] == "yucatan")
    camina = [s for s in hoja["sellos"] if s.get("caminata")]
    assert [(s["ruta"], s["hecho"], s["version"]) for s in camina] == [("progreso" + SUF, True, "Versión caminata")]
    assert f"{base['km']:g} km" in camina[0]["detalle"]
    assert not any(s.get("caminata") and s["estado"] == "candado" for s in hoja["sellos"])
    from dashboard import premios as motor
    assert hoja["cuenta"] == f"1 de {len(motor.destinos('yucatan'))} destinos"   # the same destination walked and run is one
    # walking it again: «×2» works as in the running stamp
    post(cl, "progreso", version="caminar")
    corrida(web_ctx, uid, "b", "2026-11-26", base["km"] + 1)
    s = next(s for s in next(h for h in cl.get("/api/viaje").json()["pasaporte"]["hojas"] if h["pais"] == "yucatan")["sellos"] if s.get("caminata"))
    assert s["idas"] == 2 and s["numero"] == 2


def grupo_de(ctx, uid):
    with ctx.sesiones() as db:
        g = Grupo(nombre="Los Fieras")
        db.add(g)
        db.flush()
        db.add(MiembroGrupo(grupo_id=g.id, usuario_id=uid, rol="admin"))
        db.commit()
        return g.id


def test_group_version_at_the_start_and_not_switched(web_ctx):
    uid, cl = listo(web_ctx)
    gid = grupo_de(web_ctx, uid)

    def elegir(ruta, **extra):
        return cl.post(f"/api/grupos/{gid}/viaje/elegir", data={"csrf": token(cl), "pais": "yucatan", "ruta": ruta, **extra})

    d = cl.get(f"/api/grupos/{gid}/viaje").json()
    assert d["version"] == "correr" and d["puede_version"] is True and all("versiones" in x and x["version"] == "correr" for x in d["rutas"])
    assert elegir("progreso", version="x").status_code == 400
    r = elegir("progreso", version="caminar")
    assert r.status_code == 200
    d = r.json()
    assert d["version"] == "caminar" and d["puede_version"] is False and d["ruta"]["id"] == "progreso" + SUF
    km = datos_viaje.ruta_de("yucatan", "progreso" + SUF)["km"]
    assert d["ruta"]["km"] == km and next(x for x in d["rutas"] if x["id"] == d["ruta"]["id"])["vista"]["version"] == "Progreso · versión caminata"
    assert elegir("progreso", version="correr").status_code == 400
    assert elegir("progreso" + SUF).status_code == 200   # the walking id alone: same trip, nothing changes
    cl.post(f"/api/grupos/{gid}/viaje/abandonar", data={"csrf": token(cl), "ruta": "progreso" + SUF})
    assert elegir("progreso", version="correr").json()["ruta"]["id"] == "progreso"
    cl.post(f"/api/grupos/{gid}/viaje/abandonar", data={"csrf": token(cl), "ruta": "progreso"})
    d = cl.get(f"/api/grupos/{gid}/viaje").json()
    assert d["version"] == "correr"


def test_other_version_line_says_what_is_true_after_abandoning(web_ctx):
    """Simulation: 56 km saved on the running version; the walking version of the same destination keeps its own km (0), so its line must not
    promise «sigues desde el km 56»."""
    uid, cl = listo(web_ctx)
    empezar(cl, "progreso")
    garmin(web_ctx, uid, "a", "2026-11-25", 5)
    assert cl.post("/api/viaje/abandonar", data={"csrf": token(cl), "ruta": "progreso"}).status_code == 200
    fila = next(x for x in cl.get("/api/viaje").json()["rutas"] if x["id"] == "progreso")
    assert "sigues desde el km 5" in fila["vista"]["mini"] and fila["versiones"]["correr"]["mini"] == fila["vista"]["mini"]
    cam = fila["versiones"]["caminar"]
    assert "sigues desde" not in cam["mini"] and cam["mini"] == "Si la escoges, la empiezas desde cero." and cam["resumen"].startswith("0 de ")


def _con_sobrante(web_ctx):
    """Progreso (30 km) done with 80 km run on 2026-11-26: 50 km are left over. Returns (uid, client)."""
    uid, cl = listo(web_ctx)
    empezar(cl, "progreso")
    garmin(web_ctx, uid, "a", "2026-11-26", 80)
    assert cl.get("/api/viaje").json()["estado"] == "llego"
    return uid, cl


def _km_en_ruta(web_ctx, uid):
    """(km on the route in progress, km saved for the next route) of a person, straight from the engine."""
    from web import viaje_estado
    from web.modelos import Usuario
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        viaje = viaje_estado.viaje_de(db, u)
        t = viaje_estado.tramo_abierto(db, viaje)
        return round(viaje_estado.km_actual(db, u, viaje), 3), (t.retenido_km or 0.0), (t.traido_km or 0.0)


def test_leftovers_larger_than_the_route_never_complete_it_and_the_rest_stays_saved(web_ctx):
    """Simulation 2: a route chosen with saved km read «Hecha» 20/20 at once. At least max(1 km, 10 %) must still be done."""
    uid, cl = _con_sobrante(web_ctx)   # 50 km left over
    ruta = datos_viaje.ruta_de("yucatan", "izamal" + SUF)
    r = post(cl, "izamal" + SUF)
    assert r.status_code == 200 and r.json()["estado"] == "en_camino" and "llegada_ahora" not in r.json()
    km, guardados, traido = _km_en_ruta(web_ctx, uid)
    falta = max(1.0, 0.1 * ruta["km"])
    assert abs(km - (ruta["km"] - falta)) < 0.01 and abs(traido - km) < 0.01
    assert abs(guardados - (50 - km)) < 0.01   # what did not fit is kept, not lost


def test_leftovers_smaller_than_the_route_are_all_used(web_ctx):
    uid, cl = listo(web_ctx)
    empezar(cl, "progreso")
    total = datos_viaje.ruta_de("yucatan", "progreso")["km"]
    garmin(web_ctx, uid, "a", "2026-11-26", total + 3)
    assert cl.get("/api/viaje").json()["estado"] == "llego"
    post(cl, "izamal" + SUF)
    km, guardados, traido = _km_en_ruta(web_ctx, uid)
    assert abs(km - 3.0) < 0.01 and guardados == 0.0 and abs(traido - 3.0) < 0.01


def test_the_kept_remainder_is_offered_to_the_following_route(web_ctx):
    uid, cl = _con_sobrante(web_ctx)
    post(cl, "izamal" + SUF)
    km1, guardados1, _ = _km_en_ruta(web_ctx, uid)
    post(cl, "chichen" + SUF)   # leaves Izamal half way: its km stay on it; the saved remainder goes to the new route
    km2, guardados2, traido2 = _km_en_ruta(web_ctx, uid)
    assert guardados1 > 0 and traido2 > 0 and abs((traido2 + guardados2) - guardados1) < 0.02
    assert abs(km2 - traido2) < 0.01


def test_hoy_card_says_what_the_person_started_with_and_what_stays_saved(web_ctx):
    uid, cl = _con_sobrante(web_ctx)
    post(cl, "izamal" + SUF)
    trae = hoy_viaje(cl)["trae"]
    assert trae["km"] > 0 and trae["guardados"] > 0


def test_passport_counts_destinations_whichever_version_and_does_not_list_them_as_pending(web_ctx):
    """Simulation: Progreso and Izamal won walking; the sheet must say «2 de N destinos», not offer the running Progreso/Izamal as pending,
    and the total says how many stamps came with the group."""
    uid, cl = listo(web_ctx)
    post(cl, "progreso", version="caminar")
    corrida(web_ctx, uid, "a", "2026-11-25", 10.5)
    post(cl, "izamal" + SUF)
    corrida(web_ctx, uid, "b", "2026-11-26", 20.5)
    d = cl.get("/api/viaje").json()
    hoja = next(h for h in d["pasaporte"]["hojas"] if h["pais"] == "yucatan")
    from dashboard import premios as motor
    assert hoja["cuenta"] == f"2 de {len(motor.destinos('yucatan'))} destinos"
    pendientes = [s["ruta"] for s in hoja["sellos"] if s["estado"] == "candado"]
    assert "progreso" not in pendientes and "izamal" not in pendientes and "chichen" in pendientes
    assert d["pasaporte"]["texto_total"] == "2 sellos"


def test_default_version_follows_what_the_person_does(web_ctx):
    """Simulation: three walkers ended on the running version by accident. The preselected version comes from the last 8 weeks."""
    uid, cl = listo(web_ctx)
    d = cl.get("/api/viaje").json()
    assert d["version"] == "correr" and d["puede_version"] is True   # no activity at all: running, as before
    for i, dia in enumerate(("2026-11-10", "2026-11-12", "2026-11-14")):
        garmin(web_ctx, uid, f"w{i}", dia, 3.0, tipo="walking")
    garmin(web_ctx, uid, "r0", "2026-11-16", 5.0)
    d = cl.get("/api/viaje").json()
    assert d["version"] == "caminar" and all(x["id"].endswith(SUF) for x in d["rutas"])   # 3 walks of 4 activities
    for i, dia in enumerate(("2026-11-17", "2026-11-18", "2026-11-19")):
        garmin(web_ctx, uid, f"r{i + 1}", dia, 5.0)
    assert cl.get("/api/viaje").json()["version"] == "correr"   # 4 runs against 3 walks
    assert cl.get("/api/viaje?pais=holanda").json()["version"] == "correr"


# --- auto-start of the next route when nobody chooses (behaviour change, simulation 2) ------------------------------------------------

def _dia(web_ctx, dia):
    import datetime as dt
    y, mth, d = map(int, dia.split("-"))
    web_ctx.app.state.reloj = lambda: dt.datetime(y, mth, d, 12, 0, tzinfo=dt.timezone.utc)


def _arribo_caminando(web_ctx):
    """A walker finishes Progreso (walking version) on 2026-11-26 with 5 km to spare."""
    uid, cl = listo(web_ctx)
    post(cl, "progreso" + SUF)
    total = datos_viaje.ruta_de("yucatan", "progreso" + SUF)["km"]
    garmin(web_ctx, uid, "a", "2026-11-26", total + 5, "walking")
    assert cl.get("/api/viaje").json()["estado"] == "llego"
    return uid, cl


def test_auto_start_after_two_full_days_not_before_and_keeps_the_version(web_ctx):
    uid, cl = _arribo_caminando(web_ctx)
    _dia(web_ctx, "2026-11-28")   # day D+2: still waiting
    assert cl.get("/api/viaje").json()["estado"] == "llego"
    _dia(web_ctx, "2026-11-29")   # D+3: two full days passed
    d = cl.get("/api/viaje").json()
    assert d["estado"] == "en_camino" and d["version"] == "caminar" and d["ruta"]["id"].endswith(SUF) and d["ruta"]["id"] != "progreso" + SUF
    assert cl.get("/api/viaje").json()["ruta"]["id"] == d["ruta"]["id"]   # idempotent on repeated reads
    hoy = hoy_viaje(cl)
    assert hoy["auto"] is True and abs(hoy["trae"]["km"] - 5.0) < 0.01 and "desde_hoy" not in hoy


def test_no_auto_start_for_a_trip_never_started_or_abandoned_on_purpose(web_ctx):
    uid, cl = listo(web_ctx)
    _dia(web_ctx, "2026-12-20")
    assert cl.get("/api/viaje").json()["estado"] == "sin_empezar"
    post(cl, "progreso" + SUF)
    cl.post("/api/viaje/abandonar", data={"csrf": token(cl), "ruta": "progreso" + SUF})
    _dia(web_ctx, "2026-12-30")
    assert cl.get("/api/viaje").json()["estado"] == "sin_ruta"


def test_changing_an_auto_started_route_within_a_week_moves_all_its_km(web_ctx):
    uid, cl = _arribo_caminando(web_ctx)
    _dia(web_ctx, "2026-11-29")
    auto = cl.get("/api/viaje").json()["ruta"]["id"]
    garmin(web_ctx, uid, "b", "2026-11-30", 2.0, "walking")
    _dia(web_ctx, "2026-12-01")
    otra = next(r["id"] for r in cl.get("/api/viaje").json()["rutas"] if r["id"] not in (auto, "progreso" + SUF))
    km_auto, _, _ = _km_en_ruta(web_ctx, uid)
    assert km_auto >= 7.0 - 0.01   # 5 carried + 2 walked on the auto route
    post(cl, otra)
    km, guardados, traido = _km_en_ruta(web_ctx, uid)
    ruta = datos_viaje.ruta_de("yucatan", otra)
    esperado = min(7.0, ruta["km"] - max(1.0, 0.1 * ruta["km"]))
    assert abs(km - esperado) < 0.01   # nothing stayed behind on the auto route
    volver = next(r for r in cl.get("/api/viaje").json()["rutas"] if r["id"] == auto)
    assert not volver.get("avance_km")   # the auto route keeps no km: they all moved


def test_places_crossed_with_carried_km_are_dated_the_day_the_route_was_chosen(web_ctx):
    """Simulation 2: garments earned through carried km showed dates earlier than the day the route was chosen."""
    from sqlalchemy import select
    from web.modelos import PasoLugar
    uid, cl = _con_sobrante(web_ctx)   # 50 km walked on 2026-11-26
    _dia(web_ctx, "2026-12-03")
    post(cl, "izamal" + SUF)
    cl.get("/api/viaje")
    with web_ctx.sesiones() as db:
        fechas = [f for (f,) in db.execute(select(PasoLugar.fecha).where(PasoLugar.usuario_id == uid, PasoLugar.ruta == "izamal" + SUF))]
    assert fechas and all(str(f) >= "2026-12-03" for f in fechas)


# --- changing an auto-started trip is a real action, not «abandon first» (simulation 2, last batch) -------------------------------------

def test_auto_started_trip_offers_a_direct_change_and_carries_the_km(web_ctx):
    uid, cl = _arribo_caminando(web_ctx)
    _dia(web_ctx, "2026-11-29")
    d = cl.get("/api/viaje").json()
    auto = d["ruta"]["id"]
    assert d["cambio"] is True and hoy_viaje(cl)["cambio"] is True
    mirando = cl.get("/api/viaje?pais=yucatan").json()
    assert mirando["cambio"] is True and "abandona" not in mirando["textos"]["mirando"]   # the picker is a change, not «finish or abandon»
    otra = next(r["id"] for r in d["rutas"] if r["id"] not in (auto, "progreso" + SUF))
    r = post(cl, otra).json()   # direct choice: no abandon step in between
    assert r["estado"] == "en_camino" and r["ruta"]["id"] == otra and "cambio" not in r
    hoy = hoy_viaje(cl)
    assert hoy["trae"]["km"] > 0 and "cambio" not in hoy


def test_choosing_the_same_auto_started_route_confirms_it(web_ctx):
    uid, cl = _arribo_caminando(web_ctx)
    _dia(web_ctx, "2026-11-29")   # the system starts the route when first seen
    assert hoy_viaje(cl)["auto"] is True
    _dia(web_ctx, "2026-12-03")   # 4 days after: the notice and the change button are still on
    auto = cl.get("/api/viaje").json()["ruta"]["id"]
    assert hoy_viaje(cl)["auto"] is True and hoy_viaje(cl)["cambio"] is True
    km_antes = cl.get("/api/viaje").json()["km"]
    r = post(cl, auto).json()   # «keep this one»: a choice, so nothing is left to change
    assert r["ruta"]["id"] == auto and "cambio" not in r and abs(r["km"] - km_antes) < 0.01
    hoy = hoy_viaje(cl)
    assert "auto" not in hoy and "cambio" not in hoy and "cambio" not in cl.get("/api/viaje").json()
    with web_ctx.sesiones() as db:
        assert not any(t.auto_inicio for t in db.query(ViajeTramo).filter_by(usuario_id=uid).all() if not t.cerrado)


def test_choosing_another_route_leaves_no_auto_mark(web_ctx):
    uid, cl = _arribo_caminando(web_ctx)
    _dia(web_ctx, "2026-11-29")
    d = cl.get("/api/viaje").json()
    otra = next(r["id"] for r in d["rutas"] if r["id"] not in (d["ruta"]["id"], "progreso" + SUF))
    post(cl, otra)
    with web_ctx.sesiones() as db:
        abiertos = [t for t in db.query(ViajeTramo).filter_by(usuario_id=uid).all() if not t.cerrado]
        assert abiertos and not any(t.auto_inicio for t in abiertos)
    assert "auto" not in hoy_viaje(cl) and "cambio" not in hoy_viaje(cl)


def test_the_auto_notice_lasts_as_long_as_the_change_is_allowed(web_ctx):
    uid, cl = _arribo_caminando(web_ctx)
    _dia(web_ctx, "2026-11-29")   # the system starts the route when first seen
    assert hoy_viaje(cl)["auto"] is True
    _dia(web_ctx, "2026-12-06")   # 7 days after the auto start
    assert hoy_viaje(cl)["auto"] is True and hoy_viaje(cl)["cambio"] is True
    _dia(web_ctx, "2026-12-07")   # 8 days
    assert "auto" not in hoy_viaje(cl) and "cambio" not in hoy_viaje(cl)


def test_the_change_offer_ends_after_a_week(web_ctx):
    uid, cl = _arribo_caminando(web_ctx)
    _dia(web_ctx, "2026-11-29")
    assert cl.get("/api/viaje").json()["cambio"] is True
    _dia(web_ctx, "2026-12-07")   # 8 days after the auto start
    d = cl.get("/api/viaje").json()
    assert "cambio" not in d and "cambio" not in hoy_viaje(cl)
    assert "abandona" in cl.get("/api/viaje?pais=yucatan").json()["textos"]["mirando"]


def test_proxima_ruta_never_starts_a_route_the_carried_km_almost_finish():
    """Simulation 2: auto-start picked 10 km routes with 9 km carried, so people arrived again right away."""
    from web.viaje_estado import proxima_ruta
    rutas = {"yucatan": [{"id": "a", "km": 10}, {"id": "b", "km": 100}, {"id": "c", "km": 150}], "otro": [{"id": "d", "km": 20}, {"id": "e", "km": 300}]}
    en = lambda p: rutas.get(p, [])   # noqa: E731
    assert proxima_ruta("yucatan", en, set(), 4.0, traido=9.0)[1] in ("b", "c")   # 10 km is under 2x the 9 km carried
    assert proxima_ruta("yucatan", en, set(), 4.0, traido=60.0) == ("yucatan", "c")   # only 150 km is at least twice 60
    assert proxima_ruta("yucatan", en, set(), 4.0, traido=90.0) == ("yucatan", "c")   # none qualifies: the longest pending one
    from web import viaje_estado
    viaje_estado.datos_viaje.PAISES, viejos = ["yucatan", "otro"], viaje_estado.datos_viaje.PAISES
    try:   # nothing pending in the country: next country, with the same 2x rule instead of its first route
        assert proxima_ruta("yucatan", en, {"a", "b", "c"}, 4.0, traido=15.0) == ("otro", "e")
        assert proxima_ruta("yucatan", en, {"a", "b", "c"}, 4.0, traido=5.0)[0] == "otro"
    finally:
        viaje_estado.datos_viaje.PAISES = viejos



def test_round_trip_route_labels_its_last_stop_as_the_return():
    """Simulation 2: the Vuelta map showed two stops both called «Mérida»."""
    for clave in ("grupo", "grupo_caminata"):
        vuelta = next(r for r in datos_viaje.cargar("yucatan")[clave] if r["id"].startswith("vuelta"))
        assert [p["nombre"] for p in vuelta["paradas"]].count("Mérida") == 0 and vuelta["paradas"][-1]["nombre"] == "Mérida (regreso)"
    en = next(r for r in datos_viaje.cargar("yucatan", "en")["grupo"] if r["id"] == "vuelta")
    assert en["paradas"][-1]["nombre"] == "Mérida (back)"
    assert datos_viaje.cargar("yucatan")["inicio"]["nombre"] == "Mérida"   # the start keeps its name


def _sin_reloj(web_ctx, uid):
    from web.modelos import AvisoOculto
    with web_ctx.sesiones() as db:
        db.add(AvisoOculto(usuario_id=uid, aviso_id="paso_reloj", huella="0"))
        db.commit()


def test_no_watch_answer_preselects_walking_for_the_person_and_for_their_group(web_ctx):
    uid, cl = listo(web_ctx)
    assert cl.get("/api/viaje").json()["version"] == "correr"
    _sin_reloj(web_ctx, uid)
    d = cl.get("/api/viaje").json()
    assert d["version"] == "caminar" and all(x["id"].endswith(SUF) for x in d["rutas"])
    # a group created by that person starts on the walking routes too (no route yet)
    with web_ctx.sesiones() as db:
        g = Grupo(nombre="Los Ancona", creado_por=uid)
        db.add(g)
        db.flush()
        db.add(MiembroGrupo(grupo_id=g.id, usuario_id=uid, rol="admin"))
        db.commit()
        gid = g.id
    dg = cl.get(f"/api/grupos/{gid}/viaje").json()
    assert dg["estado"] == "sin_empezar" and dg["version"] == "caminar" and all(x["id"].endswith(SUF) for x in dg["rutas"])
    garmin(web_ctx, uid, "r0", "2026-11-16", 5.0)   # a run is a run: the answer alone does not override what they do
    assert cl.get("/api/viaje").json()["version"] == "correr"


def test_personal_change_mode_rows_say_what_each_route_would_start_with(web_ctx):
    """Simulation 3, day 8: the picker said one number, the new route another. Each row promises what choosing it gives."""
    uid, cl = _arribo_caminando(web_ctx)
    garmin(web_ctx, uid, "c", "2026-11-27", 40.0, "walking")   # a lot of leftover km before the system starts the next route
    _dia(web_ctx, "2026-11-30")
    d = cl.get("/api/viaje").json()
    auto = d["ruta"]["id"]
    assert d["cambio"] is True
    otras = [r for r in d["rutas"] if r["id"] != auto and not r["hecha"]]   # a finished route says so instead of promising km
    assert otras and all("llevaria" in r for r in otras)
    for r in otras:
        assert r["avance_km"] == r["llevaria"]["km"] and r["llevaria"]["total"] == r["km"]
        assert r["llevaria"]["casi"] == (r["llevaria"]["km"] >= 0.9 * r["km"])
    elegida = min(otras, key=lambda r: r["km"])
    promesa = elegida["llevaria"]
    post(cl, elegida["id"])
    km, guardados, _ = _km_en_ruta(web_ctx, uid)
    assert abs(km - promesa["km"]) < 0.06 and abs(guardados - promesa["guardados"]) < 0.06


def test_other_countries_wait_for_the_first_arrival(web_ctx):
    """Simulation 3: Holanda and the Camino were offered to someone who had not finished a first route. They show after the first arrival."""
    uid, cl = listo(web_ctx)
    assert [p["id"] for p in cl.get("/api/viaje").json()["paises"]] == ["yucatan"]
    post(cl, "progreso" + SUF)
    assert [p["id"] for p in cl.get("/api/viaje").json()["paises"]] == ["yucatan"]   # on the way is not arrived
    garmin(web_ctx, uid, "a", "2026-11-26", datos_viaje.ruta_de("yucatan", "progreso" + SUF)["km"] + 1, "walking")
    assert cl.get("/api/viaje").json()["estado"] == "llego"
    assert [p["id"] for p in cl.get("/api/viaje").json()["paises"]] == ["yucatan", "holanda", "camino_primitivo"]


def test_siguiente_zona_goes_to_a_zone_with_pending_routes_not_back_to_level_one_of_the_same_one():
    """Simulation 6: with every route of the zone done the system wrapped to level 1 of the same zone («Progreso 30 km» again)."""
    from web import viaje_estado
    from web.viaje_estado import proxima_ruta, siguiente_zona
    rutas = {"z1": [{"id": "a", "km": 10}], "z2": [{"id": "b", "km": 30}, {"id": "c", "km": 90}], "z3": [{"id": "d", "km": 20}]}
    en = lambda p: rutas.get(p, [])   # noqa: E731
    viaje_estado.datos_viaje.PAISES, viejos = ["z1", "z2", "z3"], viaje_estado.datos_viaje.PAISES
    try:
        assert siguiente_zona("z3", en, {"d", "a"}) == ("z2", [{"id": "b", "km": 30}, {"id": "c", "km": 90}])   # wraps to a zone NOT finished
        assert proxima_ruta("z3", en, {"d", "a"}, 4.0)[0] == "z2"
        assert siguiente_zona("z1", en, {"a", "b", "c", "d"}) is None   # everything done anywhere: nothing to recommend
    finally:
        viaje_estado.datos_viaje.PAISES = viejos


def test_zone_finished_text_names_the_next_zone_and_its_first_route():
    from types import SimpleNamespace
    from web import viaje, viaje_estado
    request = SimpleNamespace(state=SimpleNamespace(idioma="es", unidades="km"))
    rutas = {"yucatan": [{"id": "a", "km": 10, "nombre": "A"}], "holanda": [{"id": "x", "km": 90, "nombre": "Larga"}, {"id": "y", "km": 20, "nombre": "Corta"}]}
    en = lambda p: rutas.get(p, [])   # noqa: E731
    pais = {"corto": "Yucatán"}
    texto = viaje.texto_zona_terminada(request, "yucatan", pais, en, {"a"}, True)
    assert texto.startswith("Terminaron Yucatán. Siguiente zona: ") and texto.endswith(" · Corta. Elijan la siguiente ruta; si no, el viaje sigue solo en unos días."), texto   # the shortest pending of the next zone
    assert viaje.texto_zona_terminada(request, "yucatan", pais, en, set(), True) is None   # the zone is not finished: nothing to say
    assert viaje.texto_zona_terminada(request, "yucatan", pais, en, {"a"}, False).startswith("Terminaste Yucatán")
    assert viaje_estado.primera_pendiente(rutas["holanda"])["id"] == "y"


def test_proxima_ruta_shortest_picks_the_shortest_pending_route_not_the_recommended_one():
    """Sim6 F1: a slow family was auto-started on 100-120 km routes; `corta` takes the shortest pending one (still 2x the km carried)."""
    from web.viaje_estado import proxima_ruta
    rutas = {"yucatan": [{"id": "a", "km": 30}, {"id": "b", "km": 100}, {"id": "c", "km": 120}, {"id": "d", "km": 40}]}
    en = lambda p: rutas.get(p, [])   # noqa: E731
    assert proxima_ruta("yucatan", en, set(), 20.0)[1] == "c"   # today's rule: closest to 6 weeks at 20 km/week
    assert proxima_ruta("yucatan", en, set(), 20.0, corta=True) == ("yucatan", "a")
    assert proxima_ruta("yucatan", en, {"a"}, 20.0, corta=True) == ("yucatan", "d")   # the done one is skipped
    assert proxima_ruta("yucatan", en, set(), 20.0, 18.0, corta=True) == ("yucatan", "d")   # 30 km is under 2x the 18 km carried
    assert proxima_ruta("yucatan", en, {"a", "b", "c", "d"}, 20.0, corta=True) == ("yucatan", "a")   # all done: the shortest overall


def test_group_recommendation_goes_to_the_shortest_route_when_the_real_pace_needs_over_six_weeks():
    """Sim6 F1: the badge of a slow group (real pace = last 28 days / 4) never marks a route that takes it more than 6 weeks."""
    from web.viaje_grupo import recomendada_de_grupo
    rutas = [{"id": "a", "km": 30}, {"id": "b", "km": 100}, {"id": "c", "km": 120}]
    assert recomendada_de_grupo(rutas, 20.0, 5.0) == "a"        # the default pace picks «c» (6 weeks at 20); at a real 5 km/week that is 24 weeks
    assert recomendada_de_grupo(rutas, 20.0, 0.0) == "c"        # no data: today's rule
    assert recomendada_de_grupo(rutas, 20.0, 20.0) == "c"       # a fast group keeps it (120 km = exactly 6 weeks)
    assert recomendada_de_grupo(rutas, 20.0, 19.0) == "a"       # 6.3 weeks: over
