"""Tu viaje V8: escenas desbloqueadas (personal, grupo y pasaporte) y las fechas de paso por cada lugar."""
import json
from datetime import date

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config

import viaje as datos_viaje
from dashboard import viaje as v
from web import cuenta, datos_prueba, viaje_estado, viaje_grupo, viaje_lugares
from web.modelos import DatoGarmin, PasoLugar, Sello, Usuario, Viaje, ViajeTramo
from ayudas import listo
from test_web_viaje import corrida, elegir
from test_web_viaje_grupo import Mundo

D = date
N = lambda n: D(2026, 11, n)   # noqa: E731


def pasos(ctx, uid=None):
    with ctx.sesiones() as db:
        q = sa.select(PasoLugar)
        if uid is not None:
            q = q.where(PasoLugar.usuario_id == uid)
        return sorted((x.usuario_id, x.ruta, x.clave, x.lugar, x.fecha) for x in db.scalars(q))


def mios(ctx, uid, ruta=None):
    return {lugar: f for _, r, _, lugar, f in pasos(ctx, uid) if ruta in (None, r)}


def olvidar(ctx):
    """Como antes de esta versión: sin filas de paso y sin marcas en los tramos."""
    with ctx.sesiones() as db:
        db.execute(sa.delete(PasoLugar))
        db.execute(sa.update(ViajeTramo).values(lugares_km=None))
        db.commit()


def borrar_corrida(ctx, clave):
    with ctx.sesiones() as db:
        db.execute(sa.delete(DatoGarmin).where(DatoGarmin.clave == clave))
        db.commit()


def escenas(d):
    return {r["id"]: r["escenas"] for r in d["rutas"] if r["escenas"]}


def huecos(d, pais=0):
    return {x["ruta"]: (x["estado"], x["escenas"]) for x in d["pasaporte"]["hojas"][pais]["sellos"] if not x["grupo"]}


def sentencias(ctx, hacer):
    lista = []

    def anota(conn, cursor, statement, *a):
        lista.append(statement)
    sa.event.listen(ctx.motor, "before_cursor_execute", anota)
    try:
        hacer()
    finally:
        sa.event.remove(ctx.motor, "before_cursor_execute", anota)
    return lista


# --- ids de los lugares y piezas puras ---------------------------------------------------------------------------------------

def test_cada_lugar_tiene_un_id_fijo_y_uno_solo():
    por_id, por_nombre, destinos = {}, {}, set()
    for pais in datos_viaje.PAISES:
        p = datos_viaje.cargar(pais)
        todas = p["rutas"] + p["grupo"]
        for r in todas:
            ids = [q["id"] for q in r["paradas"]]
            assert len(ids) == len(set(ids)), r["id"]
            destinos.add(ids[-1])
        for q in [p["inicio"]] + [q for r in todas for q in r["paradas"]]:
            assert datos_viaje.ID_LUGAR.fullmatch(q["id"]), q
            q = {**q, "nombre": q["nombre"].removesuffix(" (regreso)")}   # a round trip's last stop is labelled «Mérida (regreso)»
            otro = por_id.setdefault(q["id"], q)
            assert (otro["nombre"], otro["nombre_en"], otro["dibujo"]) == (q["nombre"], q["nombre_en"], q["dibujo"]), q["id"]
            assert abs(otro["lon"] - q["lon"]) < 0.05 and abs(otro["lat"] - q["lat"]) < 0.05, q["id"]   # el mismo punto
            assert por_nombre.setdefault(q["nombre"], q["id"]) == q["id"], q["nombre"]
            assert [x["id"] for x in [datos_viaje.cargar(pais, "en")["inicio"]]] == [p["inicio"]["id"]]   # no depende del idioma
    assert len(destinos) == 20 and {"merida", "la_haya", "chichen_itza"} <= destinos
    # los ids ya guardados en la base no se pueden cambiar
    assert set(por_id) == {"merida", "dzibilchaltun", "progreso", "tixkokob", "izamal", "hoctun", "chichen_itza", "uxmal", "hopelchen",
                           "campeche", "valladolid", "cancun", "bacalar", "tulum", "la_haya", "leiden", "keukenhof", "delft", "rotterdam",
                           "kinderdijk", "haarlem", "amsterdam", "utrecht", "amersfoort", "zwolle", "giethoorn", "eindhoven",
                           "maastricht", "groninga", "arnhem", "leeuwarden", "den_oever", "alkmaar",
                           "oviedo", "grado", "salas", "tineo", "pola_allande", "grandas", "fonsagrada", "cadavo", "lugo", "san_romao", "melide",
                           "arzua", "santiago", "negreira", "olveiroa", "cee", "fisterra"}


def test_un_lugar_sin_id_truena():
    base = {"pais": "x", "inicio": ["a", "A", 0, 0, "a"], "costa": []}
    for paradas in ([["P", 0, 0, 10, "a"]], [["P Q", "P", 0, 0, 10, "a"]], [["", "P", 0, 0, 10, "a"]]):
        r = {"id": "r", "nombre": "R", "km": 10, "paradas": paradas}
        with pytest.raises(datos_viaje.ViajeError):
            datos_viaje.validar({**base, "rutas": [r], "grupo": [r]}, "x")
    r = {"id": "r", "nombre": "R", "km": 10, "paradas": [["p", "P", 0, 0, 10, "a"]]}
    with pytest.raises(datos_viaje.ViajeError):
        datos_viaje.validar({**base, "inicio": ["A", 0, 0, "a"], "rutas": [r], "grupo": [r]}, "x")


def test_piezas_puras():
    assert v.escenas("merida", "izamal", False, False) == {}
    assert v.escenas("merida", "izamal", True, False) == {"salida": "salida-merida"}
    assert v.escenas("merida", "izamal", False, True) == {"salida": "salida-merida", "llegada": "llegada-izamal"}
    assert [v.estado_hueco(*x) for x in ((False, False), (True, False), (True, True), (False, True))] == ["candado", "en_camino", "sello", "sello"]
    acts = [(N(1), 10.0), (N(2), 10.0), (N(3), 10.0)]
    assert v.eventos_de_tramo(acts, N(1), 5.0, None) == [(N(1), 5.0), (N(2), 10.0), (N(3), 10.0)]
    assert v.eventos_de_tramo(acts, N(1), 5.0, 8.0) == [(N(1), 5.0), (N(2), 3.0)]
    assert v.eventos_de_tramo(acts, N(1), 0.0, 40.0) == [(None, 10.0), (N(1), 10.0), (N(2), 10.0), (N(3), 10.0)]   # ya no hay corrida
    assert v.eventos_de_tramo([], N(1), 0.0, 7.0) == [(None, 7.0)] and v.eventos_de_tramo([], N(1), 0.0, 0.0) == []
    assert v.eventos_de_tramo(acts, N(1), 0.0, 30.0005)[-1] == (N(3), pytest.approx(10.0005))   # redondeo
    paradas = [{"id": "a", "km": 10}, {"id": "b", "km": 20}]
    r = v.pasos_por_lugar(paradas, [(N(2), 2, 12.0), (N(1), 1, 9.0), (N(1), 3, 0.5)])
    assert r == [("a", N(2), [1, 2, 3]), ("b", N(2), [1, 2, 3])]   # no minimum km
    r = v.pasos_por_lugar(paradas, [(N(2), 2, 12.0)], [(1, N(1)), (4, N(2)), (5, N(3))])   # present with 0 km from `desde` on
    assert r == [("a", N(2), [1, 2, 4])]
    assert v.pasos_por_lugar(paradas, [(None, 1, 15.0), (N(4), 2, 6.0)]) == [("b", N(4), [1, 2])]

    class T:
        def __init__(self, cerrado, km):
            self.cerrado, self.km_fijo = cerrado, km
    a, b, c, d = T(True, 20), T(True, 15), T(True, 35), T(False, None)
    assert v.vueltas([a, b, c, d], 35) == [[a, b], [c], [d]]
    assert v.vueltas([a, d], 35) == [[a, d]] and v.vueltas([], 35) == []


# --- escenas: personal --------------------------------------------------------------------------------------------------------

def test_escenas_y_huecos_del_pasaporte(web_ctx):
    uid, cl = listo(web_ctx)
    r = cl.get("/api/viaje")
    assert escenas(r.json()) == {} and all(x["escenas"] == {} for x in r.json()["rutas"]) and "llegada-" not in r.text and "salida-" not in r.text
    assert list(huecos(r.json()).values()) == [("candado", {})] * 7

    d = elegir(cl, "progreso").json()
    salida = {"salida": "salida-merida"}
    assert escenas(d) == {"progreso": salida}
    assert huecos(d)["progreso"] == ("en_camino", salida) and huecos(d)["izamal"] == ("candado", {})
    assert "llegada-" not in json.dumps(d)

    d = elegir(cl, "izamal").json()   # cambiar no esconde la salida de la anterior
    assert escenas(d) == {"progreso": salida, "izamal": salida} and huecos(d)["progreso"][0] == "en_camino"

    elegir(cl, "progreso")
    corrida(web_ctx, uid, "a", "2026-11-25", 40)
    d = cl.get("/api/viaje").json()
    ambas = {"salida": "salida-merida", "llegada": "llegada-progreso"}
    assert escenas(d) == {"progreso": ambas, "izamal": salida}
    assert huecos(d)["progreso"] == ("sello", ambas) and huecos(d)["izamal"] == ("en_camino", salida)

    d = elegir(cl, "progreso").json()   # otra vuelta: nada se esconde
    assert escenas(d)["progreso"] == ambas and huecos(d)["progreso"] == ("sello", ambas)
    borrar_corrida(web_ctx, "a")
    d = cl.get("/api/viaje").json()
    assert escenas(d)["progreso"] == ambas and huecos(d)["progreso"] == ("sello", ambas)


def test_escenas_al_mirar_otro_pais_y_sellos_de_grupo_y_ruta_perdida(web_ctx):
    uid, cl = listo(web_ctx)
    elegir(cl, "progreso")
    corrida(web_ctx, uid, "a", "2026-11-25", 36)
    p = cl.get("/api/viaje?pais=holanda").json()   # previa: Holanda sin nada, pero el pasaporte conserva lo de Yucatán
    assert p["previa"] and escenas(p) == {} and huecos(p)["progreso"][0] == "sello" and huecos(p, 1)["keukenhof"] == ("candado", {})
    d = elegir(cl, "keukenhof", pais="holanda").json()
    assert escenas(d) == {"keukenhof": {"salida": "salida-la_haya"}} and huecos(d)["progreso"][0] == "sello"
    with web_ctx.sesiones() as db:
        db.add_all([Sello(usuario_id=uid, pais="yucatan", ruta="vuelta", clave="g9", grupo_nombre="G", fecha=N(20)),
                    Sello(usuario_id=uid, pais="yucatan", ruta="fantasma", clave="p", fecha=N(20))])
        db.commit()
    todos = {(x["ruta"], x["grupo"]): x for x in cl.get("/api/viaje").json()["pasaporte"]["hojas"][0]["sellos"]}
    assert todos[("vuelta", True)]["estado"] == "sello"
    assert todos[("vuelta", True)]["escenas"] == {"salida": "salida-merida", "llegada": "llegada-merida"}
    assert todos[("fantasma", False)]["estado"] == "sello" and todos[("fantasma", False)]["escenas"] == {}


# --- fechas de paso: personal ------------------------------------------------------------------------------------------------

def test_cada_lugar_con_la_fecha_de_la_actividad_que_lo_cruzo(web_ctx):
    uid, cl = listo(web_ctx)
    elegir(cl, "campeche")   # Uxmal 19, Hopelchén 40, Campeche 60
    corrida(web_ctx, uid, "a", "2026-11-25", 15)
    cl.get("/api/viaje")
    assert pasos(web_ctx) == []
    corrida(web_ctx, uid, "b", "2026-11-26", 10)
    corrida(web_ctx, uid, "c", "2026-11-27", 5)
    r = cl.get("/api/viaje")
    assert pasos(web_ctx) == [(uid, "campeche", "p", "uxmal", N(26))]
    assert "2026-11-26" not in r.text and "uxmal\":" not in r.text and "lugares" not in r.text   # ni fechas ni la tabla por la API
    corrida(web_ctx, uid, "d", "2026-11-28", 200)
    cl.get("/api/viaje")
    cl.get("/api/viaje")
    assert mios(web_ctx, uid) == {"uxmal": N(26), "hopelchen": N(28), "campeche": N(28)}
    assert len(pasos(web_ctx)) == 3
    with web_ctx.sesiones() as db:
        assert db.scalar(sa.select(Sello.fecha)) == mios(web_ctx, uid)["campeche"]
        assert [t.lugares_km for t in db.scalars(sa.select(ViajeTramo))] == [viaje_lugares.CERRADO]
    borrar_corrida(web_ctx, "b")
    borrar_corrida(web_ctx, "d")
    cl.get("/api/viaje")
    assert len(pasos(web_ctx)) == 3   # borrar la corrida no borra la fecha


def test_cambiar_de_ruta_repetir_y_lo_que_sobra(web_ctx):
    uid, cl = listo(web_ctx)
    elegir(cl, "chichen")   # Hoctún 20, Chichén 50
    corrida(web_ctx, uid, "a", "2026-11-25", 12)
    elegir(cl, "izamal")    # Tixkokob 14
    corrida(web_ctx, uid, "b", "2026-11-26", 15)
    elegir(cl, "chichen")   # nadie abrió entre medio: al cambiar se anota
    assert mios(web_ctx, uid) == {"tixkokob": N(26)}
    corrida(web_ctx, uid, "c", "2026-11-27", 8)   # 12 + 8 = 20: pasa Hoctún
    cl.get("/data.json")
    assert mios(web_ctx, uid) == {"tixkokob": N(26), "hoctun": N(27)}
    corrida(web_ctx, uid, "d", "2026-11-28", 100)  # llega a Chichén (50) y sobran 70
    cl.get("/api/viaje")
    assert mios(web_ctx, uid, "chichen") == {"hoctun": N(27), "chichen_itza": N(28)}
    elegir(cl, "progreso")   # lo que sobró (hasta 27 de los 70) cruza Dzibilchaltún con la fecha de esa corrida
    assert mios(web_ctx, uid, "progreso") == {"dzibilchaltun": N(28)}
    corrida(web_ctx, uid, "e", "2026-11-29", 5)
    elegir(cl, "progreso")
    cl.get("/api/viaje")
    antes = pasos(web_ctx)
    elegir(cl, "progreso")   # otra vuelta: la primera fecha se queda
    corrida(web_ctx, uid, "f", "2026-11-30", 40)
    cl.get("/api/viaje")
    assert pasos(web_ctx) == antes and mios(web_ctx, uid, "progreso") == {"dzibilchaltun": N(28), "progreso": N(29)}


def test_lo_anterior_a_esta_version_se_calcula_una_vez_tambien_si_ya_termino(web_ctx):
    uid, cl = listo(web_ctx)
    elegir(cl, "chichen")
    corrida(web_ctx, uid, "a", "2026-11-25", 25)   # pasa Hoctún (20), sin llegar a Chichén (50)
    elegir(cl, "progreso")
    corrida(web_ctx, uid, "b", "2026-11-26", 40)
    cl.get("/api/viaje")   # llega a Progreso: el viaje queda sin ruta
    esperado = {"hoctun": N(25), "dzibilchaltun": N(26), "progreso": N(26)}
    assert mios(web_ctx, uid) == esperado
    for abrir in ("/data.json", "/api/viaje"):
        olvidar(web_ctx)
        cl.get(abrir)
        assert mios(web_ctx, uid) == esperado, abrir
    otra_vez = sentencias(web_ctx, lambda: (cl.get("/data.json"), cl.get("/api/viaje")))   # ya anotado: nada más
    assert not [s for s in otra_vez if "INSERT INTO pasos_lugar" in s or "UPDATE viaje_tramos" in s]


def test_hoy_anota_y_sin_nada_nuevo_no_consulta_de_mas(web_ctx):
    uid, cl = listo(web_ctx)
    elegir(cl, "izamal")
    corrida(web_ctx, uid, "a", "2026-11-25", 30)
    d = cl.get("/data.json").json()
    assert d["ui"]["viaje"]["estado"] == "en_camino" and mios(web_ctx, uid) == {"tixkokob": N(25)} and "tixkokob" not in json.dumps(d)

    def para_hoy():
        with web_ctx.sesiones() as db:
            u = db.get(Usuario, uid)
            lista = sentencias(web_ctx, lambda: viaje_estado.para_hoy(db, u, N(26), set(), True))
        return lista
    assert len(para_hoy()) == 11   # (+1: `paso.nuevo`, F3) (+1: premios nuevos, B7) 7 de antes + la de lo elegido (vestuario_puesto, V5) + la de la mascota (premios, B5)
    # ya terminado y anotado: viaje, tramos, la foto, el reloj y lo que lleva puesto (lo ganado y lo elegido), nada más
    corrida(web_ctx, uid, "b", "2026-11-26", 50)
    cl.get("/data.json")   # llega
    assert mios(web_ctx, uid) == {"tixkokob": N(25), "izamal": N(26)} and len(para_hoy()) == 8   # +1: the sello that dates the arrival (auto-start of the next route)
    lista = sentencias(web_ctx, lambda: cl.get("/api/viaje"))
    assert not [s for s in lista if s.startswith(("INSERT", "UPDATE"))]


def test_un_error_al_anotar_no_tumba_nada_y_se_reintenta(web_ctx, monkeypatch):
    uid, cl = listo(web_ctx)
    elegir(cl, "izamal")
    corrida(web_ctx, uid, "a", "2026-11-25", 30)
    bueno = viaje_lugares._anotar

    def truena(db, tramos, clave, km):
        bueno(db, tramos, clave, km)
        db.flush()
        raise RuntimeError("x")
    monkeypatch.setattr(viaje_lugares, "_anotar", truena)
    r = cl.get("/data.json")
    assert r.status_code == 200 and r.json()["ui"]["viaje"]["estado"] == "en_camino"
    assert cl.get("/api/viaje").json()["km"] == 30 and pasos(web_ctx) == []
    corrida(web_ctx, uid, "b", "2026-11-26", 50)   # la llegada y el sello no dependen de esto
    assert cl.get("/api/viaje").json()["estado"] == "llego"
    monkeypatch.setattr(viaje_lugares, "_anotar", bueno)
    cl.get("/api/viaje")
    assert mios(web_ctx, uid) == {"tixkokob": N(25), "izamal": N(26)}


def test_descarga_y_borrado_incluyen_las_fechas_de_paso(web_ctx):
    uid, cl = listo(web_ctx)
    otro, clb = listo(web_ctx, "b@x.com")
    for u, c, k in ((uid, cl, "a"), (otro, clb, "b")):
        elegir(c, "izamal")
        corrida(web_ctx, u, k, "2026-11-25", 30)
        c.get("/api/viaje")
    with web_ctx.sesiones() as db:
        usuario = db.get(Usuario, uid)
        assert cuenta.datos_de(db, usuario)["viaje.json"]["lugares"] == [
            {"pais": "yucatan", "ruta": "izamal", "origen": "p", "lugar": "tixkokob", "fecha": "2026-11-25"}]
        cuenta.borrar_cuenta(db, usuario)
    assert {x[0] for x in pasos(web_ctx)} == {otro}
    with web_ctx.sesiones() as db:   # «reiniciar» una cuenta de prueba
        datos_prueba.reiniciar(db, db.get(Usuario, otro))
    assert pasos(web_ctx) == []


def test_migracion_0030_sube_y_baja(tmp_path):
    from web import aprende
    raiz = aprende.ROOT
    eng = sa.create_engine(f"sqlite:///{tmp_path / 'm.db'}")
    cfg = Config(str(raiz / "web" / "alembic.ini"))
    cfg.set_main_option("script_location", str(raiz / "web" / "alembic"))
    with eng.begin() as con:
        cfg.attributes["connection"] = con
        command.upgrade(cfg, "0029")
        assert "pasos_lugar" not in sa.inspect(con).get_table_names()
        command.upgrade(cfg, "0030")
        assert "pasos_lugar" in sa.inspect(con).get_table_names()
        assert "lugares_km" in {c["name"] for c in sa.inspect(con).get_columns("viaje_tramos")}
        command.downgrade(cfg, "0029")
        assert "pasos_lugar" not in sa.inspect(con).get_table_names()
        assert "lugares_km" not in {c["name"] for c in sa.inspect(con).get_columns("viaje_tramos")}
        command.upgrade(cfg, "0030")


# --- grupo --------------------------------------------------------------------------------------------------------------------

@pytest.fixture
def m(web_ctx):
    return Mundo(web_ctx)


def test_escenas_del_grupo_para_cada_miembro(m):
    r = m.ver("Beto")
    assert all(x["escenas"] == {} for x in r.json()["rutas"]) and "salida-" not in r.text
    m.elegir("progreso")
    salida = {"salida": "salida-merida"}
    assert escenas(m.ver("Beto").json()) == {"progreso": salida}
    m.elegir("izamal")
    m.post("Carla", f"/grupos/{m.gid}/pausar", pausado="1")
    assert escenas(m.ver("Carla").json()) == {"progreso": salida, "izamal": salida}
    with m.ctx.sesiones() as db:
        m.nuevo(db, "Nico")   # llega después: ve las de las rutas que el grupo ha empezado
        db.commit()
    assert escenas(m.ver("Nico").json()) == {"progreso": salida, "izamal": salida}
    m.corre("Ana", 21, 125.0)   # izamal: 40 km por cada una de las 3 personas = 120
    d = m.ver("Nico").json()
    ambas = {"salida": "salida-merida", "llegada": "llegada-izamal"}
    assert d["estado"] == "llego" and escenas(d) == {"progreso": salida, "izamal": ambas}
    assert "salida-" not in json.dumps(m.cl["Nico"].get("/api/viaje").json())   # el sello es de quien lo ganó
    sello = [x for x in m.cl["Ana"].get("/api/viaje").json()["pasaporte"]["hojas"][0]["sellos"] if x["grupo"]]
    assert [(x["estado"], x["escenas"]) for x in sello] == [("sello", ambas)]
    m.dia(25)
    m.elegir("izamal")   # otra vuelta
    assert escenas(m.ver().json())["izamal"] == ambas
    m.corre("Beto", 26, 170.0)   # now 4 people (Nico joined): 160 km
    assert m.ver().json()["estado"] == "llego"
    h = m.cl["Ana"].get(f"/api/grupos/{m.gid}/viaje?pais=holanda").json()   # previa de otro país: nada empezado allá
    assert h["previa"] and escenas(h) == {}


def test_la_salida_se_queda_aunque_nadie_compartiera_al_elegirla(m):
    for n in ("Beto", "Carla", "Ana"):
        m.post(n, f"/grupos/{m.gid}/pausar", pausado="1")
    m.elegir("progreso")
    assert list(escenas(m.ver().json())) == ["progreso"]
    m.elegir("izamal")
    m.elegir("chichen")
    assert set(escenas(m.ver().json())) == {"progreso", "izamal", "chichen"}
    d = m.ver().json()
    assert d["km"] == 0 and d["otros"] == {"km": 0.0, "pct": 0.0} and pasos(m.ctx) == []
    m.post("Ana", f"/grupos/{m.gid}/pausar", pausado="0")
    m.corre("Ana", 21, 65.0)   # chichen for 3 people: Hoctún at 60
    m.ver()
    assert mios(m.ctx, m.ids["Ana"]) == {"hoctun": N(21)}


def test_lugares_del_grupo_solo_para_quien_sigue_dentro_aunque_quien_salio_haya_aportado_km(m):
    with m.ctx.sesiones() as db:
        m.nuevo(db, "Dora")
        db.commit()
    m.elegir("campeche")   # Uxmal 80, Hopelchén 165, Campeche 250
    m.corre("Beto", 21, 30.0)
    m.corre("Carla", 21, 0.5)
    m.post("Beto", f"/grupos/{m.gid}/salir")
    m.corre("Ana", 22, 60.0)    # 90.5: pasa Uxmal
    m.ver()
    a, _b = m.ids["Ana"], m.ids["Beto"]
    g = f"g{m.gid}"
    c = m.ids["Carla"]
    assert pasos(m.ctx) == sorted([(u, "campeche", g, "uxmal", N(22)) for u in (a, c, m.ids["Dora"])])   # Beto left before it: nothing new; Carla 0.5 km, Dora 0
    m.corre("Dora", 23, 80.0)   # 170.5: pasa Hopelchén
    m.ver()
    d = m.ids["Dora"]
    assert {x[0] for x in pasos(m.ctx) if x[3] == "hopelchen"} == {a, c, d}
    assert {x[0] for x in pasos(m.ctx) if x[3] == "uxmal"} == {a, c, d}   # Dora was already in the group (tramo open) when it passed Uxmal
    m.corre("Ana", 24, 100.0)   # llega
    r = m.ver()
    assert r.json()["estado"] == "llego" and "2026-11" not in r.text
    destino = {x[0]: x[4] for x in pasos(m.ctx) if x[3] == "campeche"}
    assert destino == {a: N(24), c: N(24), d: N(24)}   # Beto's km count for the trip, but he is out: no arrival
    assert sorted(destino) == sorted(s[0] for s in m.sellos())   # los mismos que ganan el sello
    antes = pasos(m.ctx)

    def tramos():
        with m.ctx.sesiones() as db:
            return db.scalars(sa.select(ViajeTramo.id)).all()
    tramos_antes = tramos()
    sentencias(m.ctx, m.ver)   # the picker after the arrival previews each route inside a SAVEPOINT that is rolled back
    assert pasos(m.ctx) == antes and tramos() == tramos_antes


def test_grupo_anterior_a_esta_version_y_borrar_grupo_o_cuenta(m):
    m.elegir("izamal")   # 3 people: Tixkokob 42, Izamal 120
    m.corre("Ana", 21, 45.0)
    m.corre("Beto", 22, 80.0)
    m.ver()
    antes = pasos(m.ctx)
    a, b = m.ids["Ana"], m.ids["Beto"]
    c = m.ids["Carla"]   # Carla never ran but was in the group
    assert {(x[0], x[3], x[4]) for x in antes} == {(u, lg, f) for u in (a, b, c) for lg, f in (("tixkokob", N(21)), ("izamal", N(22)))}
    olvidar(m.ctx)
    m.ver()   # viaje ya terminado: se calcula al abrirlo (sus tramos ya están cerrados: quien llevaba 0 km no se reconstruye)
    sin_cero = [x for x in antes if (x[0], x[3]) in {(a, "tixkokob"), (a, "izamal"), (b, "izamal")}]   # only those with their own km on that date
    assert pasos(m.ctx) == sin_cero
    olvidar(m.ctx)
    for n in ("Beto", "Carla", "Ana"):
        m.post(n, f"/grupos/{m.gid}/salir")   # al borrarse el grupo, las fechas ya quedaron anotadas y se quedan
    with m.ctx.sesiones() as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(Viaje)) == 0
    assert pasos(m.ctx) == sin_cero
    with m.ctx.sesiones() as db:
        cuenta.borrar_cuenta(db, db.get(Usuario, a))
    assert {x[0] for x in pasos(m.ctx)} == {b}


def test_borrar_cuenta_en_un_grupo_anota_antes_y_quita_solo_lo_suyo(m):
    m.elegir("campeche")
    m.corre("Ana", 21, 90.0)
    with m.ctx.sesiones() as db:   # nadie había abierto el viaje
        cuenta.borrar_cuenta(db, db.get(Usuario, m.ids["Ana"]))
    assert {(x[0], x[3], x[4]) for x in pasos(m.ctx)} == {(m.ids[n], "uxmal", N(21)) for n in ("Beto", "Carla")}   # only Ana's own rows go
    m.corre("Beto", 22, 80.0)
    m.ver("Beto")
    assert {(x[0], x[3], x[4]) for x in pasos(m.ctx) if x[3] == "hopelchen"} == {(m.ids[n], "hopelchen", N(22)) for n in ("Beto", "Carla")}


def test_un_error_al_anotar_no_tumba_el_grupo(m, monkeypatch):
    m.elegir("izamal")
    m.corre("Ana", 21, 30.0)

    def truena(*a):
        raise RuntimeError("x")
    monkeypatch.setattr(viaje_lugares, "_anotar", truena)
    assert m.ver().json()["km"] == 30
    m.post("Beto", f"/grupos/{m.gid}/salir")
    with m.ctx.sesiones() as db:
        assert viaje_grupo.viaje_de(db, m.gid) is not None
        assert db.scalar(sa.select(sa.func.count()).select_from(ViajeTramo).where(ViajeTramo.usuario_id == m.ids["Beto"],
                                                                                    ViajeTramo.cerrado.is_(True))) == 1


def test_un_miembro_con_0_km_recibe_el_lugar_y_el_sello_de_grupo(m):
    """R3: no minimum km. Carla never ran but was in the group when it passed Uxmal and arrived: place, group stamp."""
    m.elegir("campeche")   # Uxmal 80, Hopelchén 165, Campeche 250
    m.corre("Ana", 21, 90.0)
    m.ver()
    a, c = m.ids["Ana"], m.ids["Carla"]
    assert {x[0] for x in pasos(m.ctx) if x[3] == "uxmal"} == {a, m.ids["Beto"], c}
    m.corre("Ana", 22, 170.0)   # arrives
    assert m.ver().json()["estado"] == "llego"
    assert c in {s[0] for s in m.sellos() if s[2] == f"g{m.gid}"}
    assert {x[0] for x in pasos(m.ctx) if x[3] == "campeche"} == {a, m.ids["Beto"], c}
