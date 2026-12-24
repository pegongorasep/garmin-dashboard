"""R5 (docs/PLAN_RUTAS_CAMINATA.md): the walking version in the web: `version=correr|caminar` on the two «elegir» routes, the payloads
(real km, line «<ruta> · versión caminata», both lengths per route) and the passport."""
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
    total = len(datos_viaje.cargar("yucatan")["rutas"])
    assert hoja["cuenta"] == f"1 de {total}"   # the same route walked and run is one route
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
