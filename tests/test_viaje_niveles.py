"""Unlocking the ladder (docs/PLAN_NIVELES_RUTAS.md F3): personal 1-2 open, group 1-3 open; finishing level N opens N+1 and N+2. History counts:
the personal one is the person's own stamps; the group's is the group's own (never its members')."""
from datetime import date

import pytest

import viaje as datos_viaje
from web.modelos import DatoGarmin, Sello, Viaje, ViajeTramo
from ayudas import csrf_de, listo
from test_web_viaje_grupo import Mundo

D = date
NIVEL = {r["id"]: r["nivel"] for r in datos_viaje.cargar("yucatan")["rutas"]} | {r["id"]: r["nivel"] for r in datos_viaje.cargar("holanda")["rutas"]}
YUCATAN = ["progreso", "izamal", "chichen", "campeche", "cancun", "bacalar", "vuelta"]


def sello(db, uid, ruta, clave="p", pais="yucatan"):
    db.add(Sello(usuario_id=uid, pais=pais, ruta=ruta, clave=clave, fecha=D(2026, 11, 1), idas=1))
    db.commit()


def abiertas(cl, url="/api/viaje"):
    return [r["id"] for r in cl.get(url).json()["rutas"] if not r["locked"]]


def elegir(cl, ruta, url="/api/viaje/elegir", pais="yucatan"):
    return cl.post(url, data={"csrf": csrf_de(cl.get("/ajustes").text), "pais": pais, "ruta": ruta})


def test_al_empezar_solo_los_dos_primeros_y_cada_cerrada_dice_que_hacer(web_ctx):
    uid, cl = listo(web_ctx)
    d = cl.get("/api/viaje").json()
    assert abiertas(cl) == YUCATAN[:2]
    mini = {r["id"]: r["vista"]["mini"] for r in d["rutas"]}
    assert mini["chichen"] == "Termina una ruta de nivel 1 para abrirla" and mini["campeche"] == "Termina una ruta de nivel 2 para abrirla"
    assert mini["cancun"] == "Termina una ruta de nivel 3 para abrirla"   # neither level 3 nor 4 is open: still the true one
    assert mini["bacalar"].endswith("para abrirla, o hazla en grupo") and mini["vuelta"].endswith("o hazla en grupo")
    assert all(r["versiones"]["caminar"]["mini"] == mini[r["id"]] for r in d["rutas"] if r["locked"])   # the walking version is the same level


def test_una_cerrada_no_se_puede_elegir_y_una_abierta_si(web_ctx):
    uid, cl = listo(web_ctx)
    assert elegir(cl, "chichen").status_code == 400 and elegir(cl, "chichen").json() == {"error": "nivel"}
    assert elegir(cl, "chichen__caminata").status_code == 400 and cl.get("/api/viaje").json()["estado"] == "sin_empezar"
    assert elegir(cl, "izamal").status_code == 200 and cl.get("/api/viaje").json()["ruta"]["id"] == "izamal"


@pytest.mark.parametrize("terminada,abre", [("progreso", YUCATAN[:3]), ("izamal", YUCATAN[:4]), ("chichen", ["progreso", "izamal", "campeche", "cancun"]),
                                            ("cancun", ["progreso", "izamal", "bacalar", "vuelta"]), ("izamal__caminata", YUCATAN[:4]),
                                            ("kinderdijk", YUCATAN[:4]), ("vuelta", YUCATAN[:2])])
def test_terminar_el_nivel_n_abre_el_n_mas_1_y_el_n_mas_2_en_todas_las_zonas_y_versiones(web_ctx, terminada, abre):
    uid, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:   # also what was finished before the levels existed: the stamps are the history
        sello(db, uid, terminada, pais="holanda" if terminada in ("kinderdijk",) else "yucatan")
    assert abiertas(cl) == abre
    assert abiertas(cl, "/api/viaje?pais=holanda") == [r for r in ["keukenhof", "kinderdijk", "amsterdam", "giethoorn", "maastricht", "groninga",
                                                                    "vuelta_holanda"] if NIVEL[r] in {NIVEL[a] for a in abre}]


def test_lo_de_un_grupo_no_abre_nada_en_lo_personal_y_el_camino_nunca_se_cierra(web_ctx):
    uid, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:
        sello(db, uid, "chichen", clave="g1")
    assert abiertas(cl) == YUCATAN[:2]
    camino = cl.get("/api/viaje?pais=camino_primitivo").json()["rutas"]
    assert [r["locked"] for r in camino] == [False] * 6 and all(r["nivel"] is None for r in camino)


def test_un_viaje_viejo_en_una_ruta_cerrada_se_puede_dejar_y_volver_a_el(web_ctx):
    uid, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:   # started before the levels, on what is level 5 now (it was 310 km)
        viaje = Viaje(usuario_id=uid, pais="yucatan", ruta="cancun", desde=D(2026, 11, 20))
        db.add(viaje)
        db.flush()
        db.add(ViajeTramo(viaje_id=viaje.id, ruta="cancun", usuario_id=uid, desde=D(2026, 11, 20), descuento_km=0.0, abierto=D(2026, 11, 20)))
        db.commit()
    d = cl.get("/api/viaje").json()
    assert d["ruta"]["id"] == "cancun" and d["ruta"]["km"] == 310   # it keeps going: nothing was taken away
    with web_ctx.sesiones() as db:
        db.add(DatoGarmin(usuario_id=uid, tipo="actividad", clave="a", contenido={"id": "a", "startTimeLocal": "2026-11-22T07:00:00",
                                                                                   "activityType": {"typeKey": "running"}, "distance": 20000}))
        db.commit()
    assert cl.get("/api/viaje").json()["km"] == 20
    cl.post("/api/viaje/abandonar", data={"csrf": csrf_de(cl.get("/ajustes").text), "ruta": "cancun"})
    assert elegir(cl, "cancun").status_code == 200   # what was walked there belongs to a trip in progress: it can be taken up again
    assert cl.get("/api/viaje").json()["ruta"]["id"] == "cancun"


def test_el_auto_inicio_solo_escoge_rutas_abiertas(web_ctx):
    import datetime as dt
    uid, cl = listo(web_ctx)
    assert elegir(cl, "progreso").status_code == 200
    with web_ctx.sesiones() as db:   # a strong runner: the pace alone would suggest the longest routes
        from test_web_viaje import garmin
        for i in range(12):
            garmin(db, uid, f"r{i}", f"2026-11-{14 + i:02d}" if i < 11 else "2026-11-26", 3.0 if i < 11 else 40.0)
    assert cl.get("/api/viaje").json()["estado"] == "llego"
    web_ctx.app.state.reloj = lambda: dt.datetime(2026, 12, 2, 12, 0, tzinfo=dt.timezone.utc)
    d = cl.get("/api/viaje").json()
    assert d["estado"] == "en_camino" and NIVEL[d["ruta"]["id"]] <= 3


# --- group --------------------------------------------------------------------------------------------------------------------

def test_el_grupo_empieza_con_tres_abiertos_y_dice_viaje(web_ctx):
    m = Mundo(web_ctx)
    d = m.ver().json()
    assert abiertas(m.cl["Ana"], f"/api/grupos/{m.gid}/viaje") == YUCATAN[:3]
    mini = {r["id"]: r["vista"]["mini"] for r in d["rutas"]}
    assert mini["campeche"] == "Termina un viaje de nivel 2 para abrirlo" and mini["bacalar"] == "Termina un viaje de nivel 4 para abrirlo"
    assert "hazla en grupo" not in mini["vuelta"]
    assert m.elegir("campeche").status_code == 400 and m.elegir("campeche").json() == {"error": "nivel"}
    assert m.elegir("chichen").status_code == 200


def test_el_historial_del_grupo_cuenta_y_el_de_sus_miembros_no(web_ctx):
    m = Mundo(web_ctx)
    url = f"/api/grupos/{m.gid}/viaje"
    with m.ctx.sesiones() as db:
        sello(db, m.ids["Ana"], "campeche")   # a member's own history (personal stamp): not the group's
        sello(db, m.ids["Beto"], "izamal", clave="g999")   # another group's
    assert abiertas(m.cl["Ana"], url) == YUCATAN[:3]
    with m.ctx.sesiones() as db:   # the group finished level 2 (a lap closed as arrived) and holds a stamp of level 5 from before
        viaje = Viaje(grupo_id=m.gid, pais="yucatan", ruta=None, desde=D(2026, 11, 1), abandonado=False)
        db.add(viaje)
        db.flush()
        db.add(ViajeTramo(viaje_id=viaje.id, ruta="izamal", usuario_id=m.ids["Ana"], desde=D(2026, 11, 1), km_fijo=120.0, cerrado=True, terminado=True))
        sello(db, m.ids["Ana"], "cancun", clave=f"g{m.gid}")
    assert abiertas(m.cl["Ana"], url) == YUCATAN[:4] + ["bacalar", "vuelta"]   # 3 and 4 from level 2; 6 and 7 from level 5


def test_la_ruta_de_grupo_del_camino_siempre_esta_abierta(web_ctx):
    m = Mundo(web_ctx)
    filas = m.cl["Ana"].get(f"/api/grupos/{m.gid}/viaje?pais=camino_primitivo").json()["rutas"]
    assert all(not r["locked"] for r in filas) and [r["nivel"] for r in filas if r["id"] == "santiago"] == [None]
    assert m.elegir("santiago", pais="camino_primitivo").status_code == 200


# --- T3: the lock and its reason live in the card; an arrival that opens levels says so (docs/PLAN_NIVELES_RUTAS.md) ---------------------

def test_cada_cerrada_trae_candado_con_motivo_corto_y_sin_promesa_de_km(web_ctx):
    uid, cl = listo(web_ctx)
    filas = {r["id"]: r for r in cl.get("/api/viaje").json()["rutas"]}
    assert filas["chichen"]["motivo"] == "Termina una ruta de nivel 1" and filas["campeche"]["motivo"] == "Termina una ruta de nivel 2"
    assert filas["bacalar"]["motivo"].endswith("o hazla en grupo") and len(filas["bacalar"]["motivo"]) < 42   # short: it fits the card
    assert all("motivo" not in filas[i] and "llevaria" not in filas[i] for i in YUCATAN[:2])


def test_las_cerradas_de_grupo_dicen_un_viaje_de_nivel(web_ctx):
    m = Mundo(web_ctx, nombres=("Ana",))
    filas = {r["id"]: r for r in m.ver().json()["rutas"]}
    assert filas["campeche"]["locked"] and filas["campeche"]["motivo"] == "Termina un viaje de nivel 2"
    assert not filas["chichen"]["locked"] and "motivo" not in filas["chichen"]


def test_llegar_que_abre_niveles_dice_cuales_una_vez_y_repetir_no_dice_nada(web_ctx):
    from web import viaje_llegada
    uid, cl = listo(web_ctx)

    def festejo(ruta, dia, **k):
        with web_ctx.sesiones() as db:
            db.add(Sello(usuario_id=uid, pais="yucatan", ruta=ruta, clave="p", fecha=D(2026, 11, dia), idas=1))
            db.commit()
            return [q for q in viaje_llegada.de(db, uid, "p", D(2026, 11, dia))["premios"] if q["clave"].startswith("abre_")]

    uno = festejo("progreso", 1)   # level 1 opens 2 and 3; 2 was open: only Chichén Itzá is new
    assert [q["titulo"] for q in uno] == ["Desbloqueaste: Chichén Itzá"] and uno[0]["href"] == "#viaje/mio"
    assert [q["titulo"] for q in festejo("izamal", 3)] == ["Desbloqueaste: Campeche"]
    assert [q["titulo"] for q in festejo("chichen", 5)] == ["Desbloqueaste: Cancún"]   # 4 was opened by Izamal
    assert festejo("progreso__caminata", 6) == []   # the same level in the other version: nothing new
    assert festejo("campeche", 7)[0]["titulo"] == "Desbloqueaste: Bacalar"


def test_el_festejo_de_un_viaje_de_grupo_nombra_al_grupo_y_su_escalera(web_ctx):
    from web import viaje_llegada
    m = Mundo(web_ctx, nombres=("Ana",))
    with m.ctx.sesiones() as db:
        db.add(Sello(usuario_id=m.ids["Ana"], pais="yucatan", ruta="chichen", clave=f"g{m.gid}", fecha=D(2026, 11, 20), idas=1))   # an arrival is «new» only for a day
        db.commit()
        premios = viaje_llegada.de(db, m.ids["Ana"], f"g{m.gid}", D(2026, 11, 20))["premios"]
    assert [q["titulo"] for q in premios] == ["Desbloquearon: Campeche y Cancún"] and premios[0]["href"] == f"#juntos/{m.gid}/viaje"
