"""Tu viaje de grupo en Hoy (GH1): `ui.viajes_grupo` (en camino, regreso, llegada, corredores, privacidad, errores y validación)."""
import json
import re
from datetime import date

import pytest
import sqlalchemy as sa

from dashboard import validar
from web import calculo, viaje_grupo, viaje_km
from web.modelos import FotoPerfil, Grupo, MiembroGrupo, Usuario, Viaje, ViajeTramo
from ayudas import dar, listo
from test_web_viaje_grupo import Mundo, viajes_redondos  # noqa: F401 - autouse fixture: round trips

BASE = {"estado", "grupo_id", "grupo", "ruta_id", "ruta", "sentido", "km", "total", "lugares", "corredores", "zona"}


@pytest.fixture
def m(web_ctx):
    return Mundo(web_ctx)


def hoy(m, quien="Ana", dia=25, idioma="es"):
    with m.ctx.sesiones() as db:
        return viaje_grupo.para_hoy(db, db.get(Usuario, m.ids[quien]), date(2026, 11, dia), idioma)


def colores(m):
    return {p["nombre"].split()[0]: p["color"] for p in m.ver().json()["personas"]}


def otro_grupo(m, nombre, *quienes):
    with m.ctx.sesiones() as db:
        g = Grupo(nombre=nombre)
        db.add(g)
        db.flush()
        db.add_all(MiembroGrupo(grupo_id=g.id, usuario_id=m.ids[q], rol="admin" if i == 0 else "miembro") for i, q in enumerate(quienes))
        db.commit()
        return g.id


def test_mi_km_is_the_viewers_own_share_and_absent_without_km(m):
    m.elegir("progreso")
    m.corre("Ana", 21, 6.0)
    m.corre("Beto", 22, 4.0)
    assert hoy(m, "Ana")[0]["mi_km"] == 6.0 and hoy(m, "Beto")[0]["mi_km"] == 4.0
    assert "mi_km" not in hoy(m, "Carla")[0]   # nothing yet: no «Tu parte»


def test_sin_viaje_no_sale_nada(m):
    assert hoy(m) == []


def test_en_camino_forma_exacta_y_sin_fechas(m):
    m.elegir("progreso")   # 35 km desde el 20
    m.corre("Ana", 21, 6.0)
    m.corre("Beto", 22, 4.0)
    [t] = hoy(m, "Carla")
    # first week of a chosen route: the card says who can change it (the admin's name for the others)
    assert t.pop("cambiar_semana") is True and t.pop("admin_nombre") == "Ana P"
    assert set(t) == BASE | {"pct", "falta", "km_antes"}
    c = colores(m)
    assert t == {"estado": "en_camino", "grupo_id": m.gid, "grupo": "Los Fieras", "ruta_id": "progreso", "ruta": "Progreso",
                 "sentido": "ida", "zona": "yucatan", "km": 10.0, "km_antes": 6.0, "total": 35, "pct": 28.6, "falta": {"lugar": "Dzibilchaltún", "km": 8.0, "dibujo": "templo"},
                 "lugares": t["lugares"],
                 "corredores": [{"foto": None, "reloj": False, "color": c[n], "turno": k} for n, k in (("Carla", 0), ("Ana", 1), ("Beto", 2))]}
    assert [(x["nombre"], x["km"], x["dibujo"]) for x in t["lugares"]] == [("Mérida", 0, "merida"), ("Dzibilchaltún", 18, "templo"), ("Progreso", 35, "faro")]
    salida, dzi, pro = t["lugares"]
    assert set(salida) == {"nombre", "km", "dibujo"}   # la salida no da cosa ni dato
    assert dzi["nota"] == "Llegas en 8 km" and pro["nota"] == "Llegas en 25 km" and "Dzibilchaltún" in dzi["dato"] and "ganaste" not in json.dumps(t)
    assert not any("viajes_grupo" in x for x in validar.problemas({"ui": {"viajes_grupo": [t]}}))
    texto = json.dumps(t)
    assert not re.search(r"\d{4}-\d{2}", texto) and "@" not in texto


def test_km_antes_es_lo_de_antes_del_ultimo_dia_con_km(m):
    m.elegir("progreso")
    assert "km_antes" not in hoy(m)[0]   # nada que repetir sin km
    m.corre("Ana", 21, 6.0)
    m.corre("Beto", 22, 3.0)
    m.corre("Ana", 22, 1.0)
    [t] = hoy(m)
    assert (t["km"], t["km_antes"]) == (10.0, 6.0)   # el último día suma 4 km entre los dos


def test_casi_en_la_meta_no_se_redondea_a_llegado(m):
    m.elegir("progreso")
    m.corre("Ana", 21, 34.97)
    [t] = hoy(m)
    assert (t["estado"], t["km"], t["falta"]) == ("en_camino", 34.9, {"lugar": "Progreso", "km": 0.1, "dibujo": "faro"})


def test_hoy_manda_a_todos_con_turno_la_propia_al_frente_aunque_no_tenga_km(web_ctx):
    nombres = ("Ana", "Beto", "Carla", "Dani", "Eli")
    m = Mundo(web_ctx, nombres)
    m.elegir("izamal")
    for n, km in zip(nombres, (0.0, 2.0, 9.0, 0.5, 5.0)):
        if km:
            m.corre(n, 21, km)
    with web_ctx.sesiones() as db:
        db.add_all(FotoPerfil(usuario_id=m.ids[n], contenido=b"x", tipo="image/webp") for n in ("Ana", "Carla", "Beto"))
        db.commit()
    c = colores(m)
    foto = lambda n: f"/perfil/foto/{m.ids[n]}"   # noqa: E731
    # Ana (0 km) al frente, luego alfabético; el turno es la regla: tú, Carla 9, Eli 5, Beto 2, Dani (0.5 = 0, sin foto)
    assert hoy(m, "Ana")[0]["corredores"] == [
        {"foto": foto("Ana"), "reloj": False, "color": c["Ana"], "turno": 0}, {"foto": foto("Beto"), "reloj": False, "color": c["Beto"], "turno": 3},
        {"foto": foto("Carla"), "reloj": False, "color": c["Carla"], "turno": 1}, {"foto": None, "reloj": False, "color": c["Dani"], "turno": 4},
        {"foto": None, "reloj": False, "color": c["Eli"], "turno": 2}]
    assert [(q["color"], q["turno"]) for q in hoy(m, "Carla")[0]["corredores"]] == [
        (c["Carla"], 0), (c["Ana"], 3), (c["Beto"], 2), (c["Dani"], 4), (c["Eli"], 1)]


def test_la_pausa_esconde_la_tarjeta_y_a_la_persona(m):
    m.elegir("progreso")
    m.corre("Carla", 21, 8.0)
    m.corre("Beto", 21, 3.0)
    with m.ctx.sesiones() as db:
        db.add(FotoPerfil(usuario_id=m.ids["Carla"], contenido=b"x", tipo="image/webp"))
        db.commit()
    m.dia(22)
    assert m.post("Carla", f"/grupos/{m.gid}/pausar", pausado="1").status_code == 303
    assert hoy(m, "Carla") == []
    [t] = hoy(m, "Ana")
    assert len(t["corredores"]) == 2 and t["km"] == 11.0   # sus km se quedan; su cara no
    assert f"/perfil/foto/{m.ids['Carla']}" not in json.dumps(t)


def llegar(m):
    m.elegir("progreso")
    m.corre("Ana", 21, 10.0)
    m.corre("Beto", 22, 20.0)
    m.corre("Carla", 23, 8.0)   # cruza el 23


def test_la_llegada_se_detecta_desde_hoy_y_dura_tres_dias(m):
    llegar(m)
    assert m.sellos() == []   # nadie ha abierto el mapa
    [t] = hoy(m, "Beto", dia=23)
    assert len(m.sellos()) == 3 and set(t) == BASE | {"mi_km"}
    assert (t["estado"], t["km"], t["total"], t["ruta"]) == ("llego", 35, 35, "Progreso")
    c = colores(m)
    assert [q["color"] for q in t["corredores"]] == [c["Beto"], c["Ana"], c["Carla"]]
    assert hoy(m, "Beto", dia=26) == [t]   # 3 días después todavía
    assert [x["estado"] for x in hoy(m, "Beto", dia=27)] == ["en_camino"]   # 4 days after the arrival nobody chose: the next route started by itself
    assert len(m.sellos()) == 3


def test_tu_parte_dice_cuando_la_actividad_que_cruza_la_meta_se_recorto(m):
    llegar(m)   # Ana 10 + Beto 20 + Carla 8 on a 35 km route: Carla's run is trimmed to 5 km
    [carla] = hoy(m, "Carla", dia=23)
    assert carla["mi_km"] == 5.0 and carla["mi_tope"] is True
    [beto] = hoy(m, "Beto", dia=23)
    assert beto["mi_km"] == 20.0 and "mi_tope" not in beto   # nothing of his was cut


def test_llegada_vieja_se_sella_pero_no_se_muestra(m):
    llegar(m)
    assert hoy(m, dia=28) == [] and len(m.sellos()) == 3


def test_regreso_a_donde_se_regresa_y_lugares_al_reves(m):
    llegar(m)
    assert hoy(m, dia=23)[0]["estado"] == "llego"
    m.dia(24)
    assert m.elegir("progreso", sentido="regreso").status_code == 200
    m.corre("Ana", 25, 5.0)
    [t] = hoy(m)
    assert (t["estado"], t["sentido"], t["ruta_id"], t["ruta"], t["km"]) == ("en_camino", "regreso", "progreso", "Mérida", 8.0)   # 5 + Carla's 3 km beyond the finish
    assert [(x["nombre"], x["km"]) for x in t["lugares"]] == [("Progreso", 0), ("Dzibilchaltún", 17), ("Mérida", 35)]
    assert t["falta"] == {"lugar": "Dzibilchaltún", "km": 9.0, "dibujo": "templo"}


def test_la_segunda_llegada_tambien_sale_aunque_el_sello_sea_viejo(m):
    llegar(m)
    assert hoy(m, dia=23)[0]["estado"] == "llego"
    m.dia(24)
    assert m.elegir("progreso", sentido="regreso").status_code == 200
    m.corre("Ana", 27, 36.0)   # el sello es del 23 (más de 3 días); esta llegada, del 27
    [t] = hoy(m, dia=28)
    assert (t["estado"], t["sentido"], t["ruta"]) == ("llego", "regreso", "Mérida")
    assert hoy(m, dia=30) == [t]


def test_abandonado_no_sale(m):
    m.elegir("progreso")
    m.corre("Ana", 21, 5.0)
    with m.ctx.sesiones() as db:
        viaje_grupo.abandonar(db, m.gid, "progreso", date(2026, 11, 22))
        db.commit()
    assert hoy(m) == []


def test_varios_grupos_por_nombre_y_uno_que_truena_no_esconde_los_demas(web_ctx, monkeypatch):
    m = Mundo(web_ctx, ("Ana", "Beto"))
    g2 = otro_grupo(m, "abejas", "Ana", "Beto")
    otro_grupo(m, "Sin viaje", "Ana")
    m.elegir("progreso")
    m.elegir("izamal", gid=g2)
    assert [(t["grupo"], t["ruta_id"]) for t in hoy(m)] == [("abejas", "izamal"), ("Los Fieras", "progreso")]
    real = viaje_grupo._lugares

    def truena(db, viaje, d):
        if viaje.grupo_id == g2:
            raise RuntimeError("falló")
        return real(db, viaje, d)
    monkeypatch.setattr(viaje_grupo, "_lugares", truena)
    assert [t["grupo_id"] for t in hoy(m)] == [m.gid]


# --- en /data.json ---------------------------------------------------------------------------------------------------------------

def con_grupo(ctx, uid, nombre="Los Fieras", ruta="progreso"):
    """Un grupo con viaje en camino desde el 20 de noviembre y un solo miembro (`uid`)."""
    with ctx.sesiones() as db:
        g = Grupo(nombre=nombre)
        db.add(g)
        db.flush()
        db.add(MiembroGrupo(grupo_id=g.id, usuario_id=uid, rol="admin"))
        db.flush()
        viaje_grupo.elegir(db, g.id, "yucatan", ruta, date(2026, 11, 20))
        db.commit()
        return g.id


def corre(ctx, uid, km, dia="2026-11-21"):
    from test_web_viaje_hoy import garmin
    garmin(ctx, uid, f"c{dia}-{km}", dia, km)


def test_data_json_propio_lo_trae_y_la_llegada_se_detecta_ahi(web_ctx):
    uid, cl = listo(web_ctx)   # hoy = 25 de noviembre
    assert "viajes_grupo" not in cl.get("/data.json").json()["ui"]
    gid = con_grupo(web_ctx, uid)
    corre(web_ctx, uid, 10)
    d = cl.get("/data.json").json()
    assert validar.problemas(d) == []
    assert [(t["grupo_id"], t["estado"], t["km"]) for t in d["ui"]["viajes_grupo"]] == [(gid, "en_camino", 10.0)]
    corre(web_ctx, uid, 30, "2026-11-24")
    assert cl.get("/data.json").json()["ui"]["viajes_grupo"][0]["estado"] == "llego"
    with web_ctx.sesiones() as db:
        assert db.scalar(sa.select(Viaje.ruta)) is None
        assert all(t.terminado for t in db.scalars(sa.select(ViajeTramo)))


def test_un_nombre_de_grupo_que_parece_liga_no_tumba_hoy(web_ctx):
    uid, cl = listo(web_ctx)
    con_grupo(web_ctx, uid, nombre="http://los-fieras")
    r = cl.get("/data.json")
    assert r.status_code == 200 and r.json()["ui"]["viajes_grupo"][0]["grupo"] == "http://los-fieras"


def test_un_error_no_tumba_hoy(web_ctx, monkeypatch):
    uid, cl = listo(web_ctx)
    con_grupo(web_ctx, uid)

    def truena(*a, **k):
        raise RuntimeError("falló")
    monkeypatch.setattr(viaje_grupo.viaje_km, "de_personas", truena)
    r = cl.get("/data.json")
    assert r.status_code == 200 and "viajes_grupo" not in r.json()["ui"] and r.json()["hoy"]


def test_coach_y_calculo_sin_viaje_no_lo_ven(web_ctx):
    uid, cl = listo(web_ctx, "atleta@x.com")
    con_grupo(web_ctx, uid)
    _, coach = listo(web_ctx, "coach@x.com", con_plan=False)
    dar(cl, "coach@x.com")
    assert "viajes_grupo" not in coach.get(f"/a/{uid}/data.json").json()["ui"]
    assert cl.get("/data.json").json()["ui"]["viajes_grupo"]
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        assert "viajes_grupo" not in calculo.calcular(db, u)["ui"]
        assert "viajes_grupo" not in calculo.calcular_base(db, u)["ui"]


# --- validar ---------------------------------------------------------------------------------------------------------------------

def test_validar_acepta_y_rechaza():
    llego = {"estado": "llego", "grupo_id": 1, "grupo": "G", "ruta_id": "x", "ruta": "X", "sentido": "ida", "km": 1, "total": 1,
             "lugares": [{"nombre": "A", "km": 0, "dibujo": "faro"}], "corredores": [{"foto": None, "reloj": False, "color": 1}]}
    camino = {**llego, "estado": "en_camino", "pct": 1.0, "falta": {"lugar": "A", "km": 1}}
    revisa = lambda v: any("ui.viajes_grupo" in p for p in validar.problemas({"ui": {"viajes_grupo": v}}))   # noqa: E731
    uno = {"foto": "/perfil/foto/3", "color": 12}
    assert not revisa([llego, camino]) and not revisa([]) and not revisa([{**llego, "corredores": [uno] * 3, "sentido": "regreso"}])
    assert revisa(llego) and revisa(["x"])
    for malo in ({**llego, "desde": "2026-11-25"}, {**llego, "pct": 1}, {**camino, "estado": "llego"}, {**llego, "estado": "invitar"},
                 {**llego, "estado": ["llego"]}, {**llego, "grupo_id": "1"}, {**llego, "sentido": "vuelta"},
                 {**llego, "lugares": [{"nombre": "A", "km": 0, "dibujo": "faro", "lat": 1}]},
                 {**llego, "corredores": [uno] * 13}, {**llego, "corredores": [{**uno, "turno": "0"}]}, {**llego, "corredores": [{**uno, "nombre": "Ana"}]},
                 {**llego, "corredores": [{**uno, "foto": "/otra/3"}]}, {**llego, "corredores": [{**uno, "color": 0}]},
                 {**llego, "corredores": [{**uno, "color": 13}]}, {**llego, "corredores": [{**uno, "color": "1"}]},
                 {**camino, "falta": {"lugar": "A", "km": 1, "fecha": "x"}}):
        assert revisa([malo]), malo


# --- los circulitos de «Tus grupos» (`GET /api/grupos` › `cabezas`) ------------------------------------------------------------------

def lista(m, quien="Ana"):
    return {g["id"]: g for g in m.cl[quien].get("/api/grupos").json()}


def pausa(m, quien, gid=None):
    with m.ctx.sesiones() as db:
        db.query(MiembroGrupo).filter_by(grupo_id=gid or m.gid, usuario_id=m.ids[quien]).one().pausado = True
        db.commit()


def test_cabezas_la_propia_primero_y_las_dos_con_mas_km_de_la_semana(web_ctx):
    nombres = ("Ana", "Beto", "Carla", "Dani", "Eli")
    m = Mundo(web_ctx, nombres, dia_ini=25)   # miércoles: la semana empieza el lunes 23
    m.corre("Beto", 22, 30.0)                  # domingo anterior: no cuenta
    m.corre("Beto", 23, 2.0)
    m.corre("Carla", 23, 5.0)
    m.corre("Carla", 24, 4.0, tipo="walking")
    m.corre("Dani", 24, 0.9)                   # menos de 1 km
    m.corre("Dani", 24, 20.0, tipo="cycling")
    m.corre("Eli", 25, 6.0)
    with web_ctx.sesiones() as db:
        db.add_all(FotoPerfil(usuario_id=m.ids[n], contenido=b"x", tipo="image/webp") for n in ("Ana", "Eli"))
        db.commit()
    foto = lambda n: f"/perfil/foto/{m.ids[n]}"   # noqa: E731
    # sin viaje: el color va por orden de membresía. Carla (9 km) y Eli (6) en orden alfabético
    g = lista(m)[m.gid]
    assert set(g) == {"id", "nombre", "miembros_n", "cabezas", "sin_leer", "chat", "caras"} and g["miembros_n"] == 5
    assert g["cabezas"] == [{"foto": foto("Ana"), "color": 1}, {"foto": None, "color": 3}, {"foto": foto("Eli"), "color": 5}]
    # quien está entre las que más llevan no sale dos veces, y va primero
    assert [c["color"] for c in lista(m, "Eli")[m.gid]["cabezas"]] == [5, 2, 3]
    pausa(m, "Carla")   # en pausa: fuera, entra la siguiente y nadie cambia de color
    assert [c["color"] for c in lista(m)[m.gid]["cabezas"]] == [1, 2, 5]


def test_cabezas_sin_km_tambien_salen_y_en_pausa_solo_la_propia(m):
    assert [c["color"] for c in lista(m)[m.gid]["cabezas"]] == [1, 2, 3]   # lunes sin km: salen igual
    pausa(m, "Carla")
    assert [c["color"] for c in lista(m)[m.gid]["cabezas"]] == [1, 2]
    pausa(m, "Ana")
    assert lista(m)[m.gid]["cabezas"] == [{"foto": None, "color": 1}]
    pausa(m, "Ana")
    assert lista(m)[m.gid]["cabezas"] == [{"foto": None, "color": 1}]


def test_cabezas_con_viaje_usan_su_color_y_cada_grupo_el_suyo(m):
    otro = otro_grupo(m, "Otros", "Carla", "Ana")
    m.elegir("progreso")
    m.corre("Carla", 21, 4.0)
    c = colores(m)
    todos = lista(m)
    assert [q["color"] for q in todos[m.gid]["cabezas"]] == [c["Ana"], c["Beto"], c["Carla"]]
    assert [q["color"] for q in todos[otro]["cabezas"]] == [2, 1]   # Ana primero, con su lugar en la membresía
    pausa(m, "Ana")   # con tramo, en pausa conserva su color
    assert lista(m)[m.gid]["cabezas"] == [{"foto": None, "color": c["Ana"]}]


def test_cabezas_pide_los_km_una_sola_vez(m, monkeypatch):
    otro_grupo(m, "Otros", "Carla", "Ana")
    llamadas = []
    real = viaje_km.de_personas
    monkeypatch.setattr(viaje_km, "de_personas", lambda db, ids, desde: llamadas.append((set(ids), desde)) or real(db, ids, desde))
    lista(m)
    una = ({m.ids["Beto"], m.ids["Carla"]}, date(2026, 11, 16))
    assert llamadas == [una, una]   # una de `cabezas_de` y una de `caras_de` (Viajes V3), ninguna por grupo



def test_cabezas_sin_km_gana_la_foto_como_en_los_cabezones(web_ctx):
    m = Mundo(web_ctx, ("Ana", "Beto", "Carla", "Dani", "Eli"), dia_ini=25)
    with web_ctx.sesiones() as db:
        db.add_all(FotoPerfil(usuario_id=m.ids[n], contenido=b"x", tipo="image/webp") for n in ("Dani", "Eli"))
        db.commit()
    # Ana mira: tú, y como nadie lleva km, las dos con foto (Dani y Eli) antes que Beto y Carla
    assert [c["color"] for c in lista(m)[m.gid]["cabezas"]] == [1, 4, 5]


# --- las caritas del selector de grupos de Viajes (`GET /api/grupos` › `caras`) ---------------------------------------------------------

def test_caras_del_selector_sin_ti_las_que_mas_corren_y_mas_n(web_ctx):
    m = Mundo(web_ctx, ("Ana", "Beto", "Carla", "Dani", "Eli", "Fer"), dia_ini=25)
    m.corre("Ana", 23, 50.0)                   # quien mira: nunca sale
    m.corre("Fer", 23, 9.0)
    m.corre("Dani", 24, 7.0)
    m.corre("Beto", 24, 0.5)                   # menos de 1 km cuenta 0
    with web_ctx.sesiones() as db:
        db.add(FotoPerfil(usuario_id=m.ids["Eli"], contenido=b"x", tipo="image/webp"))
        db.commit()
    g = lista(m)[m.gid]
    assert g["caras"]["mas"] == 2                                   # 5 personas sin Ana: salen 3 y faltan 2
    assert [c["iniciales"] for c in g["caras"]["caras"]] == ["DP", "EP", "FP"]   # Fer y Dani (más km) y Eli (con foto), en orden alfabético
    assert all(c["color"] != lista(m)[m.gid]["cabezas"][0]["color"] for c in g["caras"]["caras"])
    assert [bool(c["foto"]) for c in g["caras"]["caras"]] == [False, True, False]
    pausa(m, "Fer")                                                  # quien está en pausa no sale ni cuenta
    g = lista(m)[m.gid]
    assert g["caras"]["mas"] == 1 and "F" not in [c["iniciales"][0] for c in g["caras"]["caras"]]
