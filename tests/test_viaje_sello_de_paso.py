"""Sello de una ruta al pasar por su destino (ya recorriste toda): pieza pura, personal, grupo, hacia atrás y migración."""
from datetime import date

import sqlalchemy as sa
from alembic import command
from alembic.config import Config

import viaje as datos_viaje
from dashboard import viaje as v
from web.modelos import Sello, ViajeTramo
from ayudas import listo
from test_web_viaje import corrida, elegir
from test_web_viaje_grupo import Mundo

N = lambda n: date(2026, 11, n)   # noqa: E731
CAMINO = "camino_primitivo"


def sellos(ctx, uid=None, clave=None):
    with ctx.sesiones() as db:
        q = sa.select(Sello).order_by(Sello.id)
        if uid is not None:
            q = q.where(Sello.usuario_id == uid)
        return {(s.ruta, s.clave): (s.idas, s.regresos, s.fecha, bool(s.de_paso)) for s in db.scalars(q) if clave in (None, s.clave)}


# --- pieza pura ---------------------------------------------------------------------------------------------------------------

def test_rutas_que_completa_los_casos_reales_y_ninguno_en_holanda():
    c = datos_viaje.cargar(CAMINO)
    fis = datos_viaje.ruta_de(CAMINO, "fisterra")
    todas = lambda ruta, lugar: v.rutas_que_completa(c["rutas"], ruta, lugar)   # noqa: E731
    assert todas(fis, "salas") == ["salas"] and todas(fis, "pola_allande") == ["pola_allande"]
    assert todas(fis, "grandas") == ["grandas"] and todas(fis, "lugo") == ["lugo"] and todas(fis, "santiago") == ["santiago"]
    assert todas(fis, "grado") == [] and todas(fis, "fisterra") == []   # un lugar de paso no es meta; la propia ruta es su llegada
    assert todas(datos_viaje.ruta_de(CAMINO, "salas"), "salas") == [] and todas(fis, "no_existe") == []
    y = datos_viaje.cargar("yucatan")
    vuelta = datos_viaje.ruta_de("yucatan", "vuelta")   # 200 km: Chichén Itzá at 174 and Cancún at 143 are far enough for their routes
    assert v.rutas_que_completa(y["rutas"], vuelta, "chichen_itza") == ["chichen"]
    assert v.rutas_que_completa(y["rutas"], vuelta, "cancun") == ["cancun"]
    assert v.rutas_que_completa(y["rutas"], vuelta, "campeche") == []   # at 26 km: the 60 km route to Campeche is not covered yet
    assert v.rutas_que_completa(y["rutas"], datos_viaje.ruta_de("yucatan", "cancun"), "chichen_itza") == []   # at 31 km of 80: shorter than its 50
    h = datos_viaje.cargar("holanda")
    assert v.rutas_que_completa(h["rutas"], datos_viaje.ruta_de("holanda", "vuelta_holanda"), "groninga") == ["groninga"]   # the long loop passes it far enough
    for r in h["rutas"][:-1]:   # the others are not nested: nothing completes by passing
        assert all(v.rutas_que_completa(h["rutas"], r, p["id"]) == [] for p in r["paradas"]), r["id"]
    # solo si lo recorrido llega al largo de la otra ruta
    corta = {"id": "x", "km": 100, "paradas": [{"id": "salas", "km": 40}]}
    assert v.rutas_que_completa(c["rutas"], corta, "salas") == []


# --- personal -----------------------------------------------------------------------------------------------------------------

def test_personal_camino_pasar_salas_y_pola_da_sus_sellos_una_sola_vez(web_ctx):
    uid, cl = listo(web_ctx)
    elegir(cl, "fisterra", pais=CAMINO)
    corrida(web_ctx, uid, "a", "2026-11-25", 50)
    r = cl.get("/api/viaje")
    assert sellos(web_ctx) == {("salas", "p"): (1, 0, N(25), True)}
    hoja = [h for h in r.json()["pasaporte"]["hojas"] if h["pais"] == CAMINO][0]
    s = {x["ruta"]: x for x in hoja["sellos"]}["salas"]
    assert s["hecho"] and s["de_paso"] and not s["reciente"] and not s["dorado"]
    cl.get("/api/viaje"); cl.get("/data.json")
    assert sellos(web_ctx) == {("salas", "p"): (1, 0, N(25), True)}   # idempotente
    corrida(web_ctx, uid, "b", "2026-11-26", 50)   # 100 km: pasa Pola (94)
    cl.get("/api/viaje"); cl.get("/api/viaje")
    assert sellos(web_ctx) == {("salas", "p"): (1, 0, N(25), True), ("pola_allande", "p"): (1, 0, N(26), True)}


def test_personal_yucatan_chichen_via_cancun_y_la_llegada_real_quita_de_paso(web_ctx):
    uid, cl = listo(web_ctx)
    elegir(cl, "vuelta")
    corrida(web_ctx, uid, "a", "2026-11-25", 180)   # pasa Cancún (143) y Chichén Itzá (174)
    cl.get("/api/viaje")
    assert sellos(web_ctx) == {("chichen", "p"): (1, 0, N(25), True), ("cancun", "p"): (1, 0, N(25), True)}
    elegir(cl, "chichen")   # la ruta propia, desde cero (lo ya corrido se descuenta)
    corrida(web_ctx, uid, "b", "2026-11-26", 50)
    cl.get("/api/viaje")
    s = sellos(web_ctx)[("chichen", "p")]
    assert s[0] == 2 and s[3] is False   # pasó y llegó: dos veces


def test_personal_con_sello_previo_el_paso_nuevo_suma_una_ida_y_el_regreso_no_da(web_ctx):
    uid, cl = listo(web_ctx)
    elegir(cl, "chichen")
    corrida(web_ctx, uid, "a", "2026-11-25", 55)
    cl.get("/api/viaje")
    assert sellos(web_ctx)[("chichen", "p")] == (1, 0, N(25), False)
    elegir(cl, "vuelta")
    corrida(web_ctx, uid, "b", "2026-11-26", 180)   # 5 + 180: pasa Chichén (174) por la ruta vuelta
    cl.get("/api/viaje")
    assert sellos(web_ctx)[("chichen", "p")] == (2, 0, N(25), False)
    cl.get("/api/viaje")
    assert sellos(web_ctx)[("chichen", "p")][0] == 2
    # el regreso no da sellos de paso
    elegir(cl, "chichen", pais="yucatan")
    with web_ctx.sesiones() as db:
        assert db.scalar(sa.select(sa.func.count(Sello.id))) == 2   # chichen y cancun (de paso): el regreso no suma ninguno


def test_el_regreso_no_da_sello_de_paso(web_ctx):
    uid, cl = listo(web_ctx)
    elegir(cl, "fisterra", pais=CAMINO)
    corrida(web_ctx, uid, "a", "2026-11-25", 400)
    cl.get("/api/viaje")
    antes = sellos(web_ctx)
    assert {("salas", "p"), ("fisterra", "p"), ("santiago", "p")} <= set(antes)
    csrf = cl.get("/api/viaje").json().get("csrf")
    r = cl.post("/api/viaje/elegir", data={"csrf": csrf or __import__("test_web_viaje").token(cl), "pais": CAMINO, "ruta": "santiago", "sentido": "regreso"})
    assert r.status_code == 200
    corrida(web_ctx, uid, "b", "2026-11-26", 100)   # en el regreso, pasar por Lugo (a 101 km de Santiago) no suma nada a la ida
    cl.get("/api/viaje")
    despues = sellos(web_ctx)
    assert {k: x[0] for k, x in despues.items()} == {k: x[0] for k, x in antes.items()}


def test_hacia_atras_da_solo_el_sello_que_falta_con_la_fecha_del_paso(web_ctx):
    uid, cl = listo(web_ctx)
    elegir(cl, "fisterra", pais=CAMINO)
    corrida(web_ctx, uid, "a", "2026-11-25", 50)
    corrida(web_ctx, uid, "b", "2026-11-26", 50)
    cl.get("/api/viaje")
    assert {k[0] for k in sellos(web_ctx)} == {"salas", "pola_allande"}
    # como antes de esta versión: sin sellos de paso y tramos sin marca; y uno de esos sellos ya ganado de verdad (con idas = 1)
    with web_ctx.sesiones() as db:
        db.execute(sa.delete(Sello))
        db.execute(sa.update(ViajeTramo).values(pasos_sello=None))
        db.add(Sello(usuario_id=uid, pais=CAMINO, ruta="pola_allande", clave="p", fecha=N(1), idas=1, regresos=0))
        db.commit()
    cl.get("/api/viaje")
    s = sellos(web_ctx)
    assert s[("salas", "p")] == (1, 0, N(25), True)
    assert s[("pola_allande", "p")] == (1, 0, N(1), False)   # ya lo tenía: no se suma ninguna ida
    cl.get("/api/viaje"); cl.get("/api/viaje")
    assert sellos(web_ctx) == s
    with web_ctx.sesiones() as db:
        assert all(t.pasos_sello for t in db.scalars(sa.select(ViajeTramo)))


# --- grupo --------------------------------------------------------------------------------------------------------------------

def test_grupo_camino_santiago_da_sellos_g_a_todos_los_presentes_sin_minimo_de_km(web_ctx):
    m = Mundo(web_ctx)
    m.elegir("santiago", pais=CAMINO)
    m.corre("Ana", 21, 50.0)
    m.corre("Beto", 21, 0.5)   # no minimum km: Beto and Carla (0 km) were in the group
    m.ver()
    a, b, c = (m.ids[n] for n in ("Ana", "Beto", "Carla"))
    g = f"g{m.gid}"
    assert sellos(web_ctx, clave=g) == {("salas", g): (1, 0, N(21), True)}
    assert sorted(x.usuario_id for x in _todos(web_ctx)) == [a, b, c]
    m.corre("Carla", 22, 50.0)   # 100.5 km: passes Pola
    m.ver(); m.ver()
    with web_ctx.sesiones() as db:
        por = {(s.usuario_id, s.ruta): s.idas for s in db.scalars(sa.select(Sello))}
    assert por == {(u, r): 1 for u in (a, b, c) for r in ("salas", "pola_allande")}


def _todos(ctx):
    with ctx.sesiones() as db:
        return list(db.scalars(sa.select(Sello)))


# --- migración ----------------------------------------------------------------------------------------------------------------

def test_migracion_0046_sube_y_baja(tmp_path):
    from web import aprende
    raiz = aprende.ROOT
    eng = sa.create_engine(f"sqlite:///{tmp_path / 'm.db'}")
    cfg = Config(str(raiz / "web" / "alembic.ini"))
    cfg.set_main_option("script_location", str(raiz / "web" / "alembic"))
    cols = lambda con, t: {c["name"] for c in sa.inspect(con).get_columns(t)}   # noqa: E731
    with eng.begin() as con:
        cfg.attributes["connection"] = con
        command.upgrade(cfg, "0045")
        assert "de_paso" not in cols(con, "sellos")
        command.upgrade(cfg, "0046")
        assert "de_paso" in cols(con, "sellos") and "pasos_sello" in cols(con, "viaje_tramos")
        command.downgrade(cfg, "0045")
        assert "de_paso" not in cols(con, "sellos") and "pasos_sello" not in cols(con, "viaje_tramos")
        command.upgrade(cfg, "0046")
