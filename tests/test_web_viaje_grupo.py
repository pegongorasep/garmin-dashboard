"""Tu viaje V5a: viaje de grupo (API, tramos por persona, ganchos, llegada, sellos y privacidad)."""
import json
from datetime import date, datetime, timezone

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config

import viaje as datos_viaje
from web import auth, cuenta, viaje_grupo
from web.modelos import Ajustes, DatoGarmin, FotoPerfil, Grupo, MiembroGrupo, PasoLugar, Sello, Usuario, Viaje, ViajeTramo
from ayudas import csrf_de, liga, post_grupos

D = date
DIA = lambda n: datetime(2026, 11, n, 18, 0, tzinfo=timezone.utc)   # noqa: E731
CLAVES = {"estado", "puede_elegir", "es_admin", "pais", "paises", "mapa", "ruta", "km", "pct", "faltan", "textos", "rutas", "personas", "otros", "previa", "pasaporte", "version", "puede_version", "n_personas"}
CLAVES_PERSONA = {"nombre", "color", "km", "pct", "yo", "foto", "puesto"}


KM_REDONDOS = {"progreso": 35, "izamal": 70}   # the trips of this file on these routes measure this much (round numbers), whatever the group size


@pytest.fixture(autouse=True)
def viajes_redondos(monkeypatch):
    """The arithmetic of these tests uses round trips (Progreso 35 km, Izamal 70): the length a group trip starts with (km per person x members)
    is replaced for those two routes; the rule itself is tested in test_viaje_largo.py."""
    real = viaje_grupo.km_del_viaje
    monkeypatch.setattr(viaje_grupo, "km_del_viaje", lambda pais, ruta, personas: KM_REDONDOS.get(ruta) or real(pais, ruta, personas))
    reales = viaje_grupo._rutas_del_pais

    def rutas(pais, idioma="es", caminata=False, personas=None):   # the picker rows promise what the trip will measure
        return [datos_viaje.escalar_ruta(r, KM_REDONDOS[r["id"]]) if r["id"] in KM_REDONDOS and personas else r
                for r in reales(pais, idioma, caminata, personas)]
    monkeypatch.setattr(viaje_grupo, "_rutas_del_pais", rutas)


class Mundo:
    """Un grupo (el primero es admin) con personas que tienen sesión; `dia(n)` mueve el reloj al día n de noviembre de 2026."""

    def __init__(self, ctx, nombres=("Ana", "Beto", "Carla"), dia_ini=20, unido=datetime(2026, 11, 20, 12, 0)):
        self.ctx, self.ids, self.cl, self.ck, self.unido = ctx, {}, {}, {}, unido
        self.dia(dia_ini)
        with ctx.sesiones() as db:
            g = Grupo(nombre="Los Fieras")
            db.add(g)
            db.flush()
            self.gid = g.id
            for i, n in enumerate(nombres):
                self.nuevo(db, n, admin=i == 0)
            db.commit()

    def dia(self, n):
        self.ctx.app.state.reloj = lambda: DIA(n)

    def nuevo(self, db, nombre, admin=False, apellido="P", unir=True):
        u = Usuario(correo=f"{nombre.lower()}{len(self.ids)}@x.com", nombre=nombre.split("#")[0], apellido=apellido)   # «Ana#2» = otra Ana
        db.add(u)
        db.flush()
        if unir:
            db.add(MiembroGrupo(grupo_id=self.gid, usuario_id=u.id, rol="admin" if admin else "miembro", unido=self.unido))
        db.flush()
        self.ids[nombre] = u.id
        cl = self.ctx.cliente()
        cl.cookies.set(auth.COOKIE_SESION, auth.crear_sesion(db, u))
        self.cl[nombre] = cl
        return u.id

    def corre(self, quien, dia, km, clave=None, tipo="running"):
        with self.ctx.sesiones() as db:
            n = db.scalar(sa.select(sa.func.count()).select_from(DatoGarmin))
            db.add(DatoGarmin(usuario_id=self.ids[quien], tipo="actividad", clave=clave or f"a{n}",
                              contenido={"startTimeLocal": f"2026-11-{dia:02d}T07:00:00", "activityType": {"typeKey": tipo}, "distance": km * 1000}))
            db.commit()

    def ver(self, quien="Ana", gid=None):
        return self.cl[quien].get(f"/api/grupos/{gid or self.gid}/viaje")

    def elegir(self, ruta, quien="Ana", gid=None, pais="yucatan", sentido=None):
        cl = self.cl[quien]
        csrf = csrf_de(cl.get("/grupos/nuevo").text)
        return cl.post(f"/api/grupos/{gid or self.gid}/viaje/elegir", data={"csrf": csrf, "pais": pais, "ruta": ruta,
                                                                           **({} if sentido is None else {"sentido": sentido})})

    def post(self, quien, url, **campos):
        return post_grupos(self.cl[quien], url, **campos)

    def sellos(self):
        with self.ctx.sesiones() as db:
            return sorted((s.usuario_id, s.ruta, s.clave, s.grupo_nombre, s.fecha) for s in db.scalars(sa.select(Sello)))


@pytest.fixture
def m(web_ctx):
    return Mundo(web_ctx)


def por_nombre(r):
    return {p["nombre"]: p for p in r["personas"]}


# --- migración y puras --------------------------------------------------------------------------------------------------------

def test_migracion_0029_sube_y_baja(tmp_path):
    from web import aprende
    raiz = aprende.ROOT
    eng = sa.create_engine(f"sqlite:///{tmp_path / 'm.db'}")
    cfg = Config(str(raiz / "web" / "alembic.ini"))
    cfg.set_main_option("script_location", str(raiz / "web" / "alembic"))
    with eng.begin() as con:
        cfg.attributes["connection"] = con
        command.upgrade(cfg, "0028")
        assert "terminado" not in {c["name"] for c in sa.inspect(con).get_columns("viaje_tramos")}
        command.upgrade(cfg, "0029")
        cols = {c["name"]: c for c in sa.inspect(con).get_columns("viaje_tramos")}
        assert "terminado" in cols and not cols["terminado"]["nullable"]
        command.downgrade(cfg, "0028")
        assert "terminado" not in {c["name"] for c in sa.inspect(con).get_columns("viaje_tramos")}
        command.upgrade(cfg, "0029")


# --- API: permisos y forma ----------------------------------------------------------------------------------------------------

def test_permisos_y_validaciones(m, web_ctx):
    assert web_ctx.cliente().get(f"/api/grupos/{m.gid}/viaje").status_code == 401
    with web_ctx.sesiones() as db:
        m.nuevo(db, "Fuera", unir=False)
        db.commit()
    assert m.ver("Fuera").status_code == 404
    assert m.elegir("progreso", "Fuera").status_code == 404
    assert m.ver("Beto").status_code == 200
    # a plain member may start a group with no route (test_web_grupo_sin_ruta.py); with one running, only the admin
    assert m.elegir("nada").status_code == 400
    assert m.elegir("progreso", pais="atlantida").status_code == 400
    assert m.cl["Ana"].post(f"/api/grupos/{m.gid}/viaje/elegir", data={"csrf": "malo", "pais": "yucatan", "ruta": "progreso"}).status_code == 403
    with web_ctx.sesiones() as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(Viaje)) == 0   # nada empieza solo


def test_sin_empezar_lista_blanca_y_puede_elegir(m):
    a, b = m.ver("Ana").json(), m.ver("Beto").json()
    assert set(a) == CLAVES and a["estado"] == "sin_empezar" and a["puede_elegir"] is True and b["puede_elegir"] is True   # no route yet: any member may start it
    assert a["personas"] == [] and a["otros"] == {"km": 0.0, "pct": 0.0} and a["ruta"] is None
    ids = [r["id"] for r in a["rutas"]]
    assert ids == ["progreso", "izamal", "chichen", "campeche", "cancun", "bacalar", "vuelta"]   # the ladder, in level order, none repeated
    assert [r["km"] for r in a["rutas"]] == [35, 70] + [3 * k for k in (50, 60, 80, 100, 120)]   # km per person x the 3 members (the first two: round test trips)
    assert a["textos"]["ritmo"] == b["textos"]["ritmo"]
    assert a["mapa"]["vida_total"] > len(a["mapa"]["vida"]) > 0
    assert set(a["rutas"][0]) == {"id", "nombre", "km", "nivel", "locked", "dato", "dibujo", "paradas", "base", "caminata", "avance_km", "pct", "hecha", "recomendada",
                                   "en_curso", "detalle", "vista", "escenas", "escenas_regreso", "regreso_km", "regreso_pct", "sentido", "puede_regreso",
                                   "sentidos", "version", "versiones"}
    assert set(a["rutas"][0]["vista"]) == {"km", "pct", "resumen", "linea", "mini", "mapa_alt", "personas", "otros", "peloton",
                                           "titulo", "pos", "mira", "nombres", "cerca", "datos", "vida"}
    assert set(a["rutas"][0]["vista"]["peloton"]) == {"corredores", "mas_mapa", "mas"}


def test_iniciar_reparto_alfabetico_sin_ranking_y_privacidad(m):
    r = m.elegir("progreso").json()   # 35 km, desde el 20
    assert r["estado"] == "en_camino" and r["ruta"]["id"] == "progreso" and [p["nombre"] for p in r["personas"]] == ["Ana P", "Beto P", "Carla P"]
    m.corre("Carla", 21, 3.0)
    m.corre("Ana", 21, 10.5)
    m.corre("Beto", 22, 4.5)
    m.corre("Ana", 19, 99.0)   # antes de empezar: no cuenta
    r = m.ver("Beto").json()
    assert set(r) == CLAVES | {"paso", "cambiar_semana", "admin_nombre"}   # 18 km: ya cruzaron Dzibilchaltún (a 18 km en una ruta de 35)
    assert [(p["nombre"], p["km"], p["yo"]) for p in r["personas"]] == [("Ana P", 10.5, False), ("Beto P", 4.5, True), ("Carla P", 3.0, False)]
    assert all(set(p) == CLAVES_PERSONA for p in r["personas"]) and sorted(p["color"] for p in r["personas"]) == [1, 2, 3]
    assert r["km"] == 18.0 and r["otros"] == {"km": 0.0, "pct": 0.0}
    assert sum(p["pct"] for p in r["personas"]) + r["otros"]["pct"] == pytest.approx(r["pct"])
    assert sum(p["km"] for p in r["personas"]) == pytest.approx(r["km"])
    texto = json.dumps(r)
    assert "2026-" not in texto and "@" not in texto   # nunca fechas, correos ni ids
    en_curso = [x for x in r["rutas"] if x["en_curso"]]
    assert [x["id"] for x in en_curso] == ["progreso"] and en_curso[0]["avance_km"] == 18.0


def test_each_person_carries_a_ranking_position_by_km_descending(m):
    """Sim6 F1: the list paints a ranking (most km first, ties alphabetical) with no percentage; the payload order stays alphabetical (map)."""
    m.elegir("progreso")
    m.corre("Carla", 21, 3.0)
    m.corre("Ana", 21, 3.0)
    m.corre("Beto", 22, 9.0)
    r = m.ver("Beto").json()
    assert [(p["nombre"], p["puesto"]) for p in r["personas"]] == [("Ana P", 2), ("Beto P", 1), ("Carla P", 3)]


def test_nombres_repetidos_y_mismo_nombre_en_tarjetas(web_ctx):
    m = Mundo(web_ctx, ("Ana", "Ana#2"))
    m.elegir("progreso")
    assert [p["nombre"] for p in m.ver().json()["personas"]] == ["Ana P", "Ana P (2)"]


def test_pct_suman_el_total_con_redondeos_feos(web_ctx):
    m = Mundo(web_ctx, ("Ana", "Beto", "Carla", "Dani", "Eli", "Fer", "Gus", "Hugo"))
    m.elegir("izamal")   # 70 km
    for i, n in enumerate(m.ids):
        m.corre(n, 21, 3.33 + i * 0.07)
    r = m.ver().json()
    assert sum(p["pct"] for p in r["personas"]) + r["otros"]["pct"] == pytest.approx(r["pct"], abs=1e-9)
    assert sum(p["km"] for p in r["personas"]) + r["otros"]["km"] == pytest.approx(r["km"], abs=1e-9)


# --- llegada y sellos -----------------------------------------------------------------------------------------------------------

def llegar(m, exacto=False):
    """The group walks Progreso. By default it leaves leftovers for the next route (3 km of Carla's crossing run and Ana's 10 km after the
    finish); `exacto` arrives with nothing left over."""
    m.elegir("progreso")   # 35 km desde el 20
    m.corre("Ana", 21, 10.0)
    m.corre("Beto", 22, 20.0)
    m.corre("Carla", 23, 5.0 if exacto else 8.0)   # cruza: solo 5 cuentan
    if not exacto:
        m.corre("Ana", 24, 10.0)    # después de la meta: pasa a la siguiente ruta


def test_llegada_con_tres_recorta_la_que_cruza_y_da_sellos(m):
    with m.ctx.sesiones() as db:
        m.nuevo(db, "Dora")   # no aportó nada
        db.commit()
    llegar(m)
    r = m.ver().json()
    assert r["estado"] == "llego" and r["km"] == 35 and r["pct"] == 100 and r["textos"]["llego_t"] == "¡Llegaron! Progreso"
    assert {p["nombre"]: p["km"] for p in r["personas"]} == {"Ana P": 10.0, "Beto P": 20.0, "Carla P": 5.0, "Dora P": 0.0}
    assert sum(p["km"] for p in r["personas"]) == 35
    ids = m.ids
    assert m.sellos() == sorted([(ids[n], "progreso", f"g{m.gid}", "Los Fieras", D(2026, 11, 23)) for n in ("Ana", "Beto", "Carla", "Dora")])   # fecha = la que cruzó; Dora (0 km) was in the group: no minimum
    with m.ctx.sesiones() as db:
        fijos = sorted(t.km_fijo for t in db.scalars(sa.select(ViajeTramo)))
        assert fijos == [0.0, 5.0, 10.0, 20.0] and all(t.cerrado and t.terminado for t in db.scalars(sa.select(ViajeTramo)))
        assert db.scalar(sa.select(Viaje.ruta)) is None
    assert m.ver().json() == r and len(m.sellos()) == 4   # abrir otra vez no cambia nada


def test_km_de_un_dia_antes_del_cruce_van_primero_y_mismo_dia_por_usuario(m):
    m.elegir("progreso")
    m.corre("Carla", 22, 30.0)
    m.corre("Beto", 21, 4.0)   # un día antes aunque Carla tenga más
    m.corre("Ana", 22, 30.0)   # mismo día que Carla: orden por usuario (Ana antes que Carla)
    r = m.ver().json()
    assert {p["nombre"]: p["km"] for p in r["personas"]} == {"Ana P": 30.0, "Beto P": 4.0, "Carla P": 1.0}


def test_dos_aperturas_a_la_vez_dan_un_solo_sello(m):
    llegar_antes = m.elegir("progreso")
    assert llegar_antes.status_code == 200
    m.corre("Ana", 21, 40.0)
    with m.ctx.sesiones() as a, m.ctx.sesiones() as b:
        va, vb = viaje_grupo.viaje_de(a, m.gid), viaje_grupo.viaje_de(b, m.gid)
        da, db_ = viaje_grupo._Datos(a, va, m.gid), viaje_grupo._Datos(b, vb, m.gid)   # las dos leyeron antes de que llegara
        assert viaje_grupo._revisar(a, va, da, None) is not None
        a.commit()
        assert viaje_grupo._revisar(b, vb, db_, None) is None   # la segunda ve la fila ya cambiada
        b.commit()
    assert len(m.sellos()) == 3   # one per member present, not duplicated by the second opening
    with m.ctx.sesiones() as db:
        assert set(db.scalars(sa.select(Sello.idas))) == {1}
        assert sorted(t.km_fijo for t in db.scalars(sa.select(ViajeTramo))) == [0.0, 0.0, 35.0]


def test_vuelta_repetida_empieza_de_cero_y_no_duplica_el_sello(m):
    llegar(m, exacto=True)
    m.ver()
    antes = m.sellos()
    m.dia(25)
    r = m.elegir("progreso").json()   # otra vez la misma ruta, desde hoy
    assert r["estado"] == "en_camino" and r["km"] == 0 and all(p["km"] == 0 for p in r["personas"])
    assert [x for x in r["rutas"] if x["id"] == "progreso"][0]["hecha"] is True
    m.corre("Beto", 26, 36.0)
    r = m.ver().json()
    assert r["estado"] == "llego" and {p["nombre"]: p["km"] for p in r["personas"]}["Beto P"] == 35.0
    assert m.sellos() == antes   # mismo sello, misma fecha, sin duplicados
    m.ver()
    with m.ctx.sesiones() as db:   # solo Beto aportó en la segunda: una ida más, y abrir otra vez no la repite
        idas = {s.usuario_id: s.idas for s in db.scalars(sa.select(Sello))}
    assert idas == {m.ids["Ana"]: 2, m.ids["Beto"]: 2, m.ids["Carla"]: 2}   # everybody present at the second arrival, once each


def test_tras_llegar_no_suma_hasta_que_el_admin_elija(m):
    llegar(m, exacto=True)
    assert m.ver().json()["estado"] == "llego"
    m.corre("Ana", 25, 7.0)
    m.dia(25)
    r = m.ver().json()
    assert r["estado"] == "llego" and r["km"] == 35
    r = m.elegir("izamal").json()   # empieza la siguiente: lo hecho tras la llegada (el 25) pasa a ella
    assert r["estado"] == "en_camino" and r["km"] == 7.0
    m.corre("Ana", 26, 2.0)
    assert m.ver().json()["km"] == 9.0


def test_tras_llegar_los_km_sin_ruta_pasan_a_la_siguiente_como_en_el_viaje_personal(m):
    """The admin opens the app two weeks after the arrival: everything walked since (and the part of the crossing activity beyond
    the finish) goes to the next route, per person, exactly like a personal trip's leftovers."""
    llegar(m)                    # Ana 10 + Beto 20 + Carla 5 of 8 cross at Progreso; Ana's 10 on the 24th come after
    assert m.ver().json()["estado"] == "llego"
    m.corre("Ana", 25, 7.0)
    m.corre("Beto", 28, 4.0)
    m.dia(29)
    r = m.elegir("izamal").json()
    por = {p["nombre"]: p["km"] for p in r["personas"]}
    assert r["estado"] == "en_camino" and por == {"Ana P": 17.0, "Beto P": 4.0, "Carla P": 3.0} and r["km"] == 24.0
    m.corre("Carla", 30, 1.0)
    assert m.ver().json()["km"] == 25.0   # new km keep adding on top


def test_tras_abandonar_los_km_sin_ruta_siguen_sin_contar(m):
    m.elegir("progreso")
    m.corre("Ana", 21, 10.0)
    m.dia(21)
    abandonar(m, "progreso")
    m.corre("Ana", 22, 12.0)
    m.dia(23)
    r = m.elegir("izamal").json()
    assert r["km"] == 0


def test_cambiar_y_volver_conserva_el_avance(m):
    m.elegir("progreso")
    m.corre("Ana", 21, 10.0)
    m.corre("Beto", 21, 5.0)
    r = m.elegir("izamal").json()
    assert r["km"] == 0 and r["ruta"]["id"] == "izamal"
    m.corre("Ana", 22, 4.0)
    r = m.ver().json()
    assert r["km"] == 4.0
    por = {x["id"]: x for x in r["rutas"]}
    assert por["progreso"]["avance_km"] == 15.0 and por["izamal"]["avance_km"] == 4.0
    r = m.elegir("progreso").json()
    assert r["km"] == 15.0 and {p["nombre"]: p["km"] for p in r["personas"]}["Ana P"] == 10.0
    m.corre("Ana", 23, 3.0)
    assert m.ver().json()["km"] == 18.0


# --- ganchos --------------------------------------------------------------------------------------------------------------------

def test_salir_fija_los_km_en_gris_y_sin_nombre_pero_conserva_el_sello(m):
    m.elegir("progreso")
    m.corre("Beto", 21, 12.0)
    m.corre("Ana", 21, 5.0)
    assert m.post("Beto", f"/grupos/{m.gid}/salir").status_code == 303
    r = m.ver().json()
    assert [p["nombre"] for p in r["personas"]] == ["Ana P", "Carla P"] and r["otros"]["km"] == 12.0 and r["km"] == 17.0
    assert "Beto" not in json.dumps(r)
    m.corre("Beto", 22, 50.0)   # fuera: ya no suma
    m.corre("Carla", 22, 25.0)  # 17 + 25 = 42: llegan
    r = m.ver().json()
    assert r["estado"] == "llego" and r["otros"]["km"] == 12.0
    assert m.ids["Beto"] not in {s[0] for s in m.sellos()}   # whoever already left does not get what the group wins afterwards
    assert {s[0] for s in m.sellos()} == {m.ids["Ana"], m.ids["Carla"]}


def test_lo_ganado_antes_de_salir_se_queda_aunque_nadie_lo_hubiera_abierto(m):
    """Arrival and place reached while Beto was still in, but nobody opened the trip: leaving runs the check first, so he gets both."""
    m.elegir("campeche")   # Uxmal 80, Campeche 250
    m.corre("Ana", 21, 90.0)
    m.corre("Carla", 22, 170.0)   # 260 km: arrived
    assert m.post("Beto", f"/grupos/{m.gid}/salir").status_code == 303
    assert (m.ids["Beto"], "campeche", f"g{m.gid}", "Los Fieras", D(2026, 11, 22)) in m.sellos()
    with m.ctx.sesiones() as db:
        lugares = {p.lugar for p in db.scalars(sa.select(PasoLugar).where(PasoLugar.usuario_id == m.ids["Beto"]))}
    assert {"uxmal", "campeche"} <= lugares


def test_quien_pausa_sigue_ganando_pero_quien_sale_y_vuelve_no_recibe_lo_que_paso_afuera(m):
    m.elegir("campeche")   # Uxmal 80, Hopelchén 165, Campeche 250
    m.corre("Beto", 21, 1.0)
    m.corre("Carla", 21, 0.5)
    m.post("Carla", f"/grupos/{m.gid}/pausar", pausado="1")   # still a member: closes the tramo, keeps earning
    m.post("Beto", f"/grupos/{m.gid}/salir")
    m.corre("Ana", 22, 90.0)   # passes Uxmal while Beto is out
    m.ver()
    with m.ctx.sesiones() as db:
        db.add(MiembroGrupo(grupo_id=m.gid, usuario_id=m.ids["Beto"], unido=datetime(2026, 11, 25)))
        db.flush()
        viaje_grupo.entra(db, m.gid, m.ids["Beto"], D(2026, 11, 25), nuevo=False)
        db.commit()
    m.corre("Ana", 26, 100.0)   # 190 km: passes Hopelchén with Beto back
    m.ver()
    with m.ctx.sesiones() as db:
        por = {(p.usuario_id, p.lugar) for p in db.scalars(sa.select(PasoLugar))}
    a, b, c = (m.ids[n] for n in ("Ana", "Beto", "Carla"))
    assert (c, "uxmal") in por and (c, "hopelchen") in por   # paused, still a member
    assert (b, "uxmal") not in por and (b, "hopelchen") in por
    assert c in {s[0] for s in m.sellos()}   # the paused member also gets the arrival stamp
    assert (a, "uxmal") in por


def _foto(m, *quienes):
    with m.ctx.sesiones() as db:
        db.add_all(FotoPerfil(usuario_id=m.ids[q], contenido=b"x", tipo="image/webp") for q in quienes)
        db.commit()


def _peloton(m, ruta="progreso", quien="Ana"):
    return next(r for r in m.ver(quien).json()["rutas"] if r["id"] == ruta)["vista"]["peloton"]


def test_peloton_en_la_salida_tu_y_los_demas_por_nombre_con_su_foto(web_ctx):
    m = Mundo(web_ctx, ("Ana", "Beto", "Carla", "Dani", "Eli", "Fer", "Gus"))
    _foto(m, "Ana", "Gus")
    p = _peloton(m, quien="Gus")   # sin viaje: tú y los primeros por nombre; la lista sale en orden alfabético
    # 7 miembros, 6 lugares: tú (Gus), luego quienes tienen foto (Ana) y el resto por nombre; el último (Fer) queda en «+1»
    assert [q["color"] for q in p["corredores"]] == [1, 2, 3, 4, 5, 7] and p["mas"] == 1 and p["mas_mapa"] == 4
    assert sum(q["mapa"] for q in p["corredores"]) == 3   # en el mapa, a lo más 3
    assert [q["foto"] for q in p["corredores"]][0] == f"/perfil/foto/{m.ids['Ana']}" and p["corredores"][-1]["foto"] == f"/perfil/foto/{m.ids['Gus']}"
    assert all(set(q) == {"color", "foto", "reloj", "mapa", "yo"} for q in p["corredores"])
    assert [q["yo"] for q in p["corredores"]] == [False] * 5 + [True]


def test_peloton_en_camino_quienes_mas_llevan_sin_orden_por_km(web_ctx):
    nombres = ("Ana", "Beto", "Carla", "Dani", "Eli", "Fer", "Gus")
    m = Mundo(web_ctx, nombres)
    m.elegir("progreso")
    for n, km in zip(nombres, (0.5, 1.0, 2.0, 7.0, 6.0, 5.0, 4.0)):
        m.corre(n, 21, km)
    color = {x["nombre"].split()[0]: x["color"] for x in m.ver().json()["personas"]}
    de = lambda p, solo_mapa=False: [n for c in p["corredores"] for n in nombres if color[n] == c["color"] and (c["mapa"] or not solo_mapa)]  # noqa: E731
    p = _peloton(m, quien="Beto")   # tú y los 5 que más llevan (sale Ana, con 0.5 km), en orden alfabético
    assert de(p) == ["Beto", "Carla", "Dani", "Eli", "Fer", "Gus"] and de(p, True) == ["Beto", "Dani", "Eli"]   # en el mapa, 3: tú y los 2 que más llevan
    assert p["mas"] == 1 and p["mas_mapa"] == 4
    p = _peloton(m, quien="Ana")    # con 0.5 km también sales tú; queda fuera quien menos lleva (Beto, 1.0)
    assert de(p) == ["Ana", "Carla", "Dani", "Eli", "Fer", "Gus"]
    p = _peloton(m, "izamal", "Gus")   # otra ruta, nadie ha corrido ahí: tú y los primeros por nombre
    assert de(p) == ["Ana", "Beto", "Carla", "Dani", "Eli", "Gus"] and p["mas"] == 1


def test_peloton_nunca_trae_a_quien_salio_o_pauso(m):
    _foto(m, "Ana", "Beto", "Carla")
    m.elegir("progreso")
    for n in ("Ana", "Beto", "Carla"):
        m.corre(n, 21, 4.0)
    assert len(_peloton(m)["corredores"]) == 3
    m.dia(22)
    assert m.post("Carla", f"/grupos/{m.gid}/pausar", pausado="1").status_code == 303
    assert m.post("Beto", f"/grupos/{m.gid}/salir").status_code == 303
    for quien in ("Ana", "Carla"):
        r = m.ver(quien).json()
        assert all(len(x["vista"]["peloton"]["corredores"]) == 1 and x["vista"]["peloton"]["mas"] == 0 for x in r["rutas"])
        texto = json.dumps(r)
        assert all(f"/perfil/foto/{m.ids[n]}" not in texto for n in ("Beto", "Carla")) and f"/perfil/foto/{m.ids['Ana']}" in texto


def test_pausar_y_volver_recupera_nombre_y_color_y_suma_desde_ese_dia(m):
    m.elegir("progreso")
    m.corre("Carla", 21, 6.0)
    color = por_nombre(m.ver().json())["Carla P"]["color"]
    m.dia(22)
    assert m.post("Carla", f"/grupos/{m.gid}/pausar", pausado="1").status_code == 303
    r = m.ver("Ana").json()
    assert "Carla P" not in por_nombre(r) and r["otros"]["km"] == 6.0
    assert "Carla" not in json.dumps(m.ver("Carla").json())   # ni ella misma sale con nombre mientras está en pausa
    m.corre("Carla", 22, 9.0)   # en pausa: no suma
    m.dia(23)
    m.corre("Carla", 23, 2.0)   # el mismo día en que vuelve: ya hecho, no cuenta
    m.post("Carla", f"/grupos/{m.gid}/pausar", pausado="0")
    m.corre("Carla", 24, 4.0)
    r = m.ver("Ana").json()
    assert por_nombre(r)["Carla P"]["color"] == color and por_nombre(r)["Carla P"]["km"] == 10.0   # 6 de antes + 4 de después
    assert r["otros"]["km"] == 0.0


def test_entrar_al_grupo_cuenta_desde_hoy_menos_lo_ya_hecho_hoy(m):
    m.elegir("progreso")
    m.dia(22)
    with m.ctx.sesiones() as db:
        m.nuevo(db, "Eli", unir=False)
        db.commit()
    m.corre("Eli", 22, 6.0)   # antes de entrar, hoy
    m.corre("Eli", 21, 50.0)
    tok = liga(m.cl["Ana"], m.gid)
    assert post_grupos(m.cl["Eli"], f"/grupos/unirse/{tok}").status_code == 303
    assert por_nombre(m.ver("Ana").json())["Eli P"]["km"] == 0.0
    m.corre("Eli", 23, 4.0)
    assert por_nombre(m.ver("Ana").json())["Eli P"]["km"] == 4.0


def test_quitar_a_alguien_fija_sus_km_y_el_admin_pasa_si_sale(m):
    m.elegir("progreso")
    m.corre("Carla", 21, 8.0)
    assert m.post("Ana", f"/grupos/{m.gid}/quitar/{m.ids['Carla']}").status_code == 303
    r = m.ver().json()
    assert r["otros"]["km"] == 8.0 and [p["nombre"] for p in r["personas"]] == ["Ana P", "Beto P"]
    m.corre("Carla", 22, 8.0)
    assert m.ver().json()["otros"]["km"] == 8.0
    m.post("Ana", f"/grupos/{m.gid}/salir")   # Beto queda de admin y puede elegir
    assert m.elegir("izamal", "Beto").status_code == 200


def test_borrar_cuenta_fija_km_deja_tramos_sin_dueno_y_sin_sello_para_ella(m):
    m.elegir("progreso")
    m.corre("Beto", 21, 12.0)
    with m.ctx.sesiones() as db:
        cuenta.borrar_cuenta(db, db.get(Usuario, m.ids["Beto"]))
    r = m.ver().json()
    assert r["otros"]["km"] == 12.0 and "Beto" not in json.dumps(r)
    with m.ctx.sesiones() as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(ViajeTramo).where(ViajeTramo.usuario_id.is_(None), ViajeTramo.km_fijo == 12.0)) == 1
    m.corre("Ana", 22, 30.0)
    r = m.ver().json()
    assert r["estado"] == "llego"
    assert {s[0] for s in m.sellos()} == {m.ids["Ana"], m.ids["Carla"]}   # Carla (0 km) was in the group at arrival; the deleted account has no stamp


def test_borrar_el_grupo_borra_viaje_y_tramos_pero_nunca_sellos(m):
    llegar(m)
    m.ver()
    for n in ("Beto", "Carla", "Ana"):
        m.post(n, f"/grupos/{m.gid}/salir")
    with m.ctx.sesiones() as db:
        assert db.get(Grupo, m.gid) is None
        assert db.scalar(sa.select(sa.func.count()).select_from(Viaje)) == 0 and db.scalar(sa.select(sa.func.count()).select_from(ViajeTramo)) == 0
    assert len(m.sellos()) == 3


def test_grupo_sin_viaje_los_ganchos_no_hacen_nada(m):
    m.post("Carla", f"/grupos/{m.gid}/pausar", pausado="1")
    m.post("Carla", f"/grupos/{m.gid}/pausar", pausado="0")
    m.post("Beto", f"/grupos/{m.gid}/salir")
    with m.ctx.sesiones() as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(Viaje)) == 0 and db.scalar(sa.select(sa.func.count()).select_from(ViajeTramo)) == 0
        viaje_grupo.entra(db, m.gid, m.ids["Ana"], D(2026, 11, 20))
        viaje_grupo.cierra(db, m.gid, m.ids["Ana"])
        viaje_grupo.borrar(db, m.gid)
        assert db.scalar(sa.select(sa.func.count()).select_from(ViajeTramo)) == 0


def test_un_miembro_en_dos_grupos_cuenta_en_los_dos_y_la_pausa_es_por_grupo(web_ctx):
    m = Mundo(web_ctx, ("Ana", "Beto"))
    with web_ctx.sesiones() as db:
        g2 = Grupo(nombre="Otros")
        db.add(g2)
        db.flush()
        db.add_all([MiembroGrupo(grupo_id=g2.id, usuario_id=m.ids["Ana"], rol="admin"), MiembroGrupo(grupo_id=g2.id, usuario_id=m.ids["Beto"])])
        db.commit()
        g2 = g2.id
    m.elegir("progreso")
    m.elegir("izamal", gid=g2)
    m.corre("Beto", 21, 9.0)
    assert m.ver(gid=g2).json()["km"] == 9.0 and m.ver().json()["km"] == 9.0   # la misma corrida en los dos
    m.post("Beto", f"/grupos/{g2}/pausar", pausado="1")
    m.corre("Beto", 22, 3.0)
    assert m.ver(gid=g2).json()["km"] == 9.0 and m.ver().json()["km"] == 12.0
    assert m.ver("Beto", gid=g2).json()["otros"]["km"] == 9.0


def test_no_se_ve_el_viaje_de_otro_grupo(web_ctx):
    m = Mundo(web_ctx, ("Ana", "Beto"))
    with web_ctx.sesiones() as db:
        g2 = Grupo(nombre="Ajeno")
        db.add(g2)
        db.flush()
        m.gid2 = g2.id
        u = Usuario(correo="z@x.com", nombre="Zoe", apellido="Q")
        db.add(u)
        db.flush()
        db.add(MiembroGrupo(grupo_id=g2.id, usuario_id=u.id, rol="admin"))
        m.ids["Zoe"] = u.id
        m.cl["Zoe"] = web_ctx.cliente()
        m.cl["Zoe"].cookies.set(auth.COOKIE_SESION, auth.crear_sesion(db, u))
        db.commit()
    m.elegir("progreso")
    assert m.ver("Zoe").status_code == 404 and m.ver("Ana", gid=m.gid2).status_code == 404
    assert m.elegir("progreso", "Zoe", gid=m.gid).status_code == 404
    assert m.elegir("izamal", "Ana", gid=m.gid2).status_code == 404
    assert "Zoe" not in json.dumps(m.ver("Ana").json())


# --- consultas ------------------------------------------------------------------------------------------------------------------

def _consultas(ctx, cl, url):
    n = []
    f = lambda *a: n.append(1)   # noqa: E731
    sa.event.listen(ctx.motor, "before_cursor_execute", f)
    try:
        r = cl.get(url)
    finally:
        sa.event.remove(ctx.motor, "before_cursor_execute", f)
    assert r.status_code == 200
    return len(n)


def test_las_consultas_no_crecen_con_los_miembros(web_ctx):
    nombres = ("Ana", "Beto", "Carla", "Dani", "Eli", "Fer", "Gus", "Hugo")
    m = Mundo(web_ctx, nombres[:2])
    m.elegir("izamal")
    for n in nombres[:2]:
        m.corre(n, 21, 3.0)
    m.ver()
    pocas = _consultas(web_ctx, m.cl["Ana"], f"/api/grupos/{m.gid}/viaje")
    with web_ctx.sesiones() as db:
        for n in nombres[2:]:
            m.nuevo(db, n)
        db.commit()
    with web_ctx.sesiones() as db:   # los nuevos también entran al viaje (como si se hubieran unido ya)
        for n in nombres[2:]:
            viaje_grupo.entra(db, m.gid, m.ids[n], D(2026, 11, 20))
        db.commit()
    for n in nombres[2:]:
        m.corre(n, 21, 2.0)
    m.ver()
    muchas = _consultas(web_ctx, m.cl["Ana"], f"/api/grupos/{m.gid}/viaje")
    assert len(m.ver().json()["personas"]) == 8
    assert muchas == pocas, (pocas, muchas)
    print("consultas con 8 miembros:", muchas)


def test_quien_llega_con_el_viaje_sin_ruta_sale_en_cero_al_empezar_la_siguiente(m):
    llegar(m)
    m.ver()
    with m.ctx.sesiones() as db:
        m.nuevo(db, "Nico")   # entra tras llegar: no hay tramo abierto
        db.commit()
        assert db.scalar(sa.select(sa.func.count()).select_from(ViajeTramo).where(ViajeTramo.usuario_id == m.ids["Nico"])) == 0
    assert "Nico P" in por_nombre(m.ver().json())   # sale en cero, con color
    m.dia(25)
    r = m.elegir("izamal").json()
    assert por_nombre(r)["Nico P"]["km"] == 0.0 and len(r["personas"]) == 4


# --- V5b: el resumen en /api/grupos/<id> ---------------------------------------------------------------------------------------

def test_resumen_en_la_pagina_del_grupo(m, web_ctx):
    def viaje(quien):
        r = m.cl[quien].get(f"/api/grupos/{m.gid}")
        assert r.status_code == 200
        return r.json()["viaje"]
    assert viaje("Ana") == {"estado": "sin_empezar", "ruta": None, "sentido": "ida"}   # the invitation shows to every member
    assert viaje("Beto") == {"estado": "sin_empezar", "ruta": None, "sentido": "ida"}   # no route yet: any member may start it
    m.elegir("progreso")
    for q in ("Ana", "Beto"):
        v = viaje(q)
        assert set(v) == {"estado", "ruta", "sentido"} and v["estado"] == "en_camino" and v["ruta"] == "Progreso"
    llegar(m)
    m.ver()   # la llegada se detecta al abrir el viaje, no en la página del grupo
    assert viaje("Beto") == {"estado": "llego", "ruta": "Progreso", "sentido": "ida"}   # el nombre sale del último tramo
    with web_ctx.sesiones() as db:
        m.nuevo(db, "Fuera", unir=False)
        db.commit()
    assert m.cl["Fuera"].get(f"/api/grupos/{m.gid}").status_code == 404


# --- V6: Holanda ---------------------------------------------------------------------------------------------------------------

def test_grupo_en_holanda_ver_pais_y_cambiar_al_llegar(m):
    a = m.ver("Ana").json()
    assert a["pais"]["id"] == "yucatan" and [p["id"] for p in a["paises"]] == ["yucatan"] and a["previa"] is False
    h = m.cl["Beto"].get(f"/api/grupos/{m.gid}/viaje?pais=holanda").json()   # un miembro también puede mirar
    ids = [r["id"] for r in h["rutas"]]
    assert h["pais"]["id"] == "holanda" and ids == ["keukenhof", "kinderdijk", "amsterdam", "giethoorn", "maastricht", "groninga", "vuelta_holanda"]
    assert m.ver("Ana").json()["pais"]["id"] == "yucatan"   # solo mirar
    for raro in ("atlantida", "", "x" * 400):
        r = m.cl["Ana"].get(f"/api/grupos/{m.gid}/viaje", params={"pais": raro})
        assert r.status_code == 200 and r.json()["pais"]["id"] == "yucatan"
    assert m.cl["Ana"].get(f"/api/grupos/{m.gid}/viaje?pais=holanda").status_code == 200
    m.elegir("progreso")
    assert m.elegir("maastricht", pais="holanda").status_code == 400   # en camino: no cambia de país
    for pais in ("yucatan", "holanda"):   # pero se puede mirar (también el país en curso), sin guardar nada
        p = m.cl["Ana"].get(f"/api/grupos/{m.gid}/viaje?pais={pais}").json()
        assert p["previa"] is True and p["estado"] == "sin_empezar" and p["pais"]["id"] == pais and p["textos"]["mirando"]
    assert m.ver("Ana").json()["estado"] == "en_camino" and "mirando" not in m.ver("Ana").json()["textos"]
    llegar(m)
    d = m.ver("Ana").json()
    assert d["estado"] == "llego" and d["previa"] is False
    p = m.cl["Ana"].get(f"/api/grupos/{m.gid}/viaje?pais=holanda").json()
    assert p["previa"] is True and p["estado"] == "sin_empezar" and p["pais"]["id"] == "holanda" and p["personas"] == [] and "Escoge" in p["textos"]["ritmo"]
    r = m.elegir("maastricht", pais="holanda")
    d = r.json()
    assert r.status_code == 200 and d["estado"] == "en_camino" and d["pais"]["id"] == "holanda" and d["ruta"]["km"] == 3 * 80   # km per person x the 3 members
    assert d["ruta"]["paradas"][1]["nombre"] == "Eindhoven"
    assert ("progreso" in [s[1] for s in m.sellos()]) and all(s[1] == "progreso" for s in m.sellos())   # sello de Yucatán intacto


def test_grupo_resumen_del_viaje_usa_el_idioma(m):
    r = m.elegir("vuelta_holanda", pais="holanda")
    assert r.status_code == 200 and r.json()["ruta"]["nombre"] == "Vuelta a Holanda"
    cl = m.cl["Ana"]
    assert cl.get(f"/api/grupos/{m.gid}").json()["viaje"] == {"estado": "en_camino", "ruta": "Vuelta a Holanda", "sentido": "ida"}
    cl.cookies.set("idioma", "en")
    assert cl.get(f"/api/grupos/{m.gid}").json()["viaje"] == {"estado": "en_camino", "ruta": "Around Holland", "sentido": "ida"}
    assert cl.get(f"/api/grupos/{m.gid}/viaje").json()["ruta"]["nombre"] == "Around Holland"


def test_cada_ruta_del_grupo_trae_su_avance_y_su_reparto(m):
    a = m.ver().json()
    assert all(r["vista"]["km"] == 0 and r["vista"]["personas"] == [] for r in a["rutas"])
    m.elegir("progreso")
    m.corre("Ana", 21, 10.0)
    m.corre("Beto", 21, 5.0)
    m.elegir("izamal")
    r = m.ver().json()
    por = {x["id"]: x["vista"] for x in r["rutas"]}
    assert por["izamal"]["personas"] == r["personas"] and por["izamal"]["otros"] == r["otros"] and por["izamal"]["linea"] == r["textos"]["siguiente"]
    assert por["progreso"]["km"] == 15.0 and por["progreso"]["mini"] == "Si la escogen, siguen desde el km 15."
    assert {p["nombre"]: p["km"] for p in por["progreso"]["personas"]} == {"Ana P": 10.0, "Beto P": 5.0, "Carla P": 0.0}
    assert por["bacalar"]["km"] == 0 and por["bacalar"]["mini"] == "Si la escogen, la empiezan desde cero."
    assert m.ver("Beto").json()["rutas"][0]["vista"]["personas"][1]["yo"] is True


# --- V8c: abandonar la ruta -----------------------------------------------------------------------------------------------------

def abandonar(m, ruta, quien="Ana", csrf=None):
    cl = m.cl[quien]
    return cl.post(f"/api/grupos/{m.gid}/viaje/abandonar", data={"csrf": csrf or csrf_de(cl.get("/grupos/nuevo").text), "ruta": ruta})


def test_abandonar_solo_el_admin_con_csrf_e_idempotente(m, web_ctx):
    assert abandonar(m, "progreso").json()["estado"] == "sin_empezar"   # sin viaje no pasa nada
    m.elegir("progreso")
    assert abandonar(m, "progreso", "Beto").status_code == 403 and abandonar(m, "progreso", csrf="malo").status_code == 403
    assert abandonar(m, "").status_code == 400
    with web_ctx.sesiones() as db:
        m.nuevo(db, "Fuera", unir=False)
        db.commit()
    assert abandonar(m, "progreso", "Fuera").status_code == 404
    assert abandonar(m, "izamal").json()["estado"] == "en_camino"   # no es la ruta actual
    m.corre("Beto", 21, 12.0)
    r = abandonar(m, "progreso")
    d = r.json()
    assert r.status_code == 200 and set(d) == CLAVES and d["estado"] == "sin_ruta" and d["ruta"] is None and d["previa"] is False
    por = {x["id"]: x for x in d["rutas"]}
    assert por["progreso"]["avance_km"] == 12.0 and not por["progreso"]["hecha"] and not por["progreso"]["en_curso"]
    assert por["progreso"]["vista"]["mini"] == "Si la escogen, siguen desde el km 12."
    assert {p["nombre"]: p["km"] for p in por["progreso"]["vista"]["personas"]}["Beto P"] == 12.0   # el reparto guardado se ve
    assert d["textos"]["llego_t"] == "" and m.sellos() == []
    assert abandonar(m, "progreso").json() == d == m.ver().json()
    miembro = m.ver("Beto").json()
    assert miembro["estado"] == "sin_ruta" and miembro["puede_elegir"] is True   # no active route: any member may pick
    for q in ("Ana", "Beto"):
        assert m.cl[q].get(f"/api/grupos/{m.gid}").json()["viaje"] == {"estado": "sin_ruta", "ruta": None, "sentido": "ida"}
    p = m.ver().json() and m.cl["Ana"].get(f"/api/grupos/{m.gid}/viaje?pais=holanda").json()
    assert p["estado"] == "sin_ruta" and p["pais"]["id"] == "holanda" and p["previa"] is False


def test_abandonar_el_grupo_cuando_ya_habia_llegado_cuenta_la_llegada(m):
    m.elegir("progreso")
    llegar(m)
    d = abandonar(m, "progreso").json()
    assert d["estado"] == "llego" and m.sellos()


def test_grupo_sin_ruta_nada_suma_aunque_entren_salgan_o_pausen(m):
    m.elegir("progreso")
    m.corre("Ana", 21, 10.0)
    m.dia(21)
    abandonar(m, "progreso")
    m.dia(22)
    m.corre("Ana", 22, 30.0)                       # sin ruta: no cuenta
    m.post("Beto", f"/grupos/{m.gid}/pausar", pausado="1")
    m.post("Beto", f"/grupos/{m.gid}/pausar", pausado="0")
    with m.ctx.sesiones() as db:
        m.nuevo(db, "Eli", unir=False)
        db.commit()
    assert post_grupos(m.cl["Eli"], f"/grupos/unirse/{liga(m.cl['Ana'], m.gid)}").status_code == 303
    m.post("Ana", f"/grupos/{m.gid}/quitar/{m.ids['Carla']}")
    m.dia(23)
    m.corre("Beto", 23, 9.0)                       # el día en que escogen, antes de escoger
    m.corre("Eli", 23, 5.0)                        # she joined while there was no route and has no tramo yet: today counts for her (T1)
    r = m.elegir("izamal").json()
    assert r["estado"] == "en_camino" and r["km"] == 5.0 and {p["nombre"] for p in r["personas"]} == {"Ana P", "Beto P", "Eli P"}
    m.corre("Beto", 23, 2.0)                       # el mismo día, ya con ruta
    assert m.ver().json()["km"] == 7.0
    abandonar(m, "izamal")
    r = m.elegir("progreso").json()                # el mismo día: nada doble y sigue donde iba
    assert r["km"] == 10.0
    assert {x["id"]: x for x in r["rutas"]}["izamal"]["avance_km"] == 7.0
    m.corre("Eli", 24, 4.0)
    assert m.ver().json()["km"] == 14.0
    with m.ctx.sesiones() as db:
        assert db.scalar(sa.select(Viaje.abandonado)) is False


def test_grupo_borrar_una_corrida_de_antes_de_escoger_no_se_come_lo_nuevo(m):
    m.elegir("progreso")
    abandonar(m, "progreso")
    m.corre("Ana", 21, 8.0, clave="vieja")
    m.dia(21)
    m.elegir("izamal")
    with m.ctx.sesiones() as db:
        db.execute(sa.delete(DatoGarmin).where(DatoGarmin.clave == "vieja"))
        db.commit()
    m.corre("Ana", 22, 5.0, clave="nueva")
    assert m.ver().json()["km"] == 5.0


# --- V14b: el regreso del grupo --------------------------------------------------------------------------------------------------

def fila(d, ruta="progreso"):
    return next(x for x in d["rutas"] if x["id"] == ruta)


def test_grupo_regreso_solo_con_la_ida_del_grupo_y_nunca_en_vuelta_completa(m):
    r = m.elegir("progreso", sentido="regreso")   # sin viaje
    assert r.status_code == 400 and r.json() == {"error": "sentido"}
    assert m.elegir("progreso", sentido="raro").status_code == 400
    assert m.ver().json()["estado"] == "sin_empezar"
    m.elegir("progreso")
    with m.ctx.sesiones() as db:   # un sello personal o de otro grupo no abre el del grupo
        db.add(Sello(usuario_id=m.ids["Ana"], pais="yucatan", ruta="izamal", clave="p", fecha=D(2026, 11, 1)))
        db.add(Sello(usuario_id=m.ids["Ana"], pais="yucatan", ruta="izamal", clave=f"g{m.gid + 1}", fecha=D(2026, 11, 1)))
        db.commit()
    for ruta in ("progreso", "izamal"):
        assert m.elegir(ruta, sentido="regreso").status_code == 400
    assert m.elegir("cancun", pais="holanda", sentido="regreso").status_code == 400
    d = m.ver().json()
    assert d["pais"]["id"] == "yucatan" and d["ruta"]["sentido"] == "ida" and not any(x["puede_regreso"] for x in d["rutas"])
    with m.ctx.sesiones() as db:   # con sello del grupo (aunque no haya tramos) sí; la vuelta completa, nunca
        for ruta in ("izamal", "vuelta"):
            db.add(Sello(usuario_id=m.ids["Beto"], pais="yucatan", ruta=ruta, clave=f"g{m.gid}", fecha=D(2026, 11, 1)))
        db.commit()
    d = m.ver("Beto").json()
    assert fila(d, "izamal")["puede_regreso"] and not fila(d, "vuelta")["puede_regreso"] and fila(d, "vuelta")["sentidos"] is None
    assert m.elegir("vuelta", sentido="regreso").status_code == 400
    assert m.elegir("izamal", "Beto", sentido="regreso").status_code == 403
    assert m.elegir("izamal", sentido="regreso").json()["ruta"]["sentido"] == "regreso"


def test_grupo_regreso_km_aparte_llegada_sellos_y_textos(m):
    llegar(m, exacto=True)
    m.dia(25)
    lugares = lambda db: db.scalar(sa.select(sa.func.count()).select_from(PasoLugar))   # noqa: E731
    r = m.elegir("progreso", sentido="regreso")   # la llegada de la ida (sin abrir antes) ya abre el regreso
    assert r.status_code == 200
    d = r.json()
    p = fila(d)
    assert set(d) == CLAVES | {"cambiar_semana"} and (d["estado"], d["km"], d["ruta"]["sentido"], p["sentido"]) == ("en_camino", 0, "regreso", "regreso")
    assert d["ruta"]["paradas"][-1]["nombre"] == "Progreso" and d["ruta"]["puede_regreso"]
    assert (p["vista"]["titulo"], p["vista"]["pos"]) == ("Regreso a Mérida", 1.0) and p["vista"] == p["sentidos"]["regreso"]
    assert p["escenas"] == {"salida": "salida-merida", "llegada": "llegada-progreso"}
    assert p["escenas_regreso"] == {"salida": "salida-progreso"} == d["ruta"]["escenas_regreso"]
    assert d["textos"]["siguiente"] == "Les faltan 17 km para Dzibilchaltún." and "de Progreso a Mérida" in d["textos"]["mapa_alt"]
    with m.ctx.sesiones() as db:
        antes = lugares(db)
    m.corre("Beto", 26, 12.0)
    m.dia(26)
    m.post("Carla", f"/grupos/{m.gid}/pausar", pausado="1")
    m.post("Carla", f"/grupos/{m.gid}/pausar", pausado="0")
    with m.ctx.sesiones() as db:
        m.nuevo(db, "Dora")
        viaje_grupo.entra(db, m.gid, m.ids["Dora"], D(2026, 11, 26))
        db.commit()
        assert {t.sentido for t in db.scalars(sa.select(ViajeTramo).where(ViajeTramo.cerrado.is_(False)))} == {"regreso"}
    d = m.ver().json()
    p = fila(d)
    assert (d["km"], p["regreso_km"], p["avance_km"], p["sentidos"]["ida"]["km"], p["vista"]["pos"]) == (12.0, 12.0, 0, 0, 0.6571)
    assert por_nombre(p["vista"])["Beto P"]["km"] == 12.0 and por_nombre(p["sentidos"]["ida"])["Beto P"]["km"] == 0
    # abandonar y cambiar de sentido: cada uno guarda lo suyo
    d = abandonar(m, "progreso").json()
    assert d["estado"] == "sin_ruta" and fila(d)["regreso_km"] == 12.0
    assert m.elegir("progreso").json()["km"] == 0
    d = m.elegir("progreso", sentido="regreso").json()
    assert d["km"] == 12.0 and d["ruta"]["sentido"] == "regreso"
    with m.ctx.sesiones() as db:
        n = db.scalar(sa.select(sa.func.count()).select_from(ViajeTramo))
    m.elegir("progreso", sentido="regreso")   # igual: nada
    with m.ctx.sesiones() as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(ViajeTramo)) == n
    m.corre("Dora", 27, 24.0)
    m.dia(27)
    d = m.ver().json()
    p = fila(d)
    assert (d["estado"], d["km"], d["ruta"]["sentido"]) == ("llego", 35, "regreso")
    assert d["textos"]["llego_t"] == "¡Llegaron! Mérida" and d["textos"]["llego_x"] == "Completaron el regreso desde Progreso."
    assert {x["nombre"]: x["km"] for x in d["personas"] if x["km"]} == {"Beto P": 12.0, "Dora P": 23.0}
    assert p["escenas_regreso"] == {"salida": "salida-progreso", "llegada": "llegada-merida"} and p["vista"]["pos"] == 0.0
    assert p["regreso_km"] == 0
    assert m.cl["Beto"].get(f"/api/grupos/{m.gid}").json()["viaje"] == {"estado": "llego", "ruta": "Mérida", "sentido": "regreso"}
    with m.ctx.sesiones() as db:
        sellos = {s.usuario_id: (s.idas, s.regresos) for s in db.scalars(sa.select(Sello))}
        assert lugares(db) == antes   # el regreso no anota lugares
    assert sellos == {m.ids["Ana"]: (1, 1), m.ids["Beto"]: (1, 1), m.ids["Carla"]: (1, 1), m.ids["Dora"]: (0, 1)}
    for quien, dorado in (("Beto", True), ("Dora", False)):
        hueco = next(x for h in m.cl[quien].get("/api/viaje").json()["pasaporte"]["hojas"] for x in h["sellos"] if x["grupo"])
        assert hueco["dorado"] is dorado and hueco["escenas_regreso"] == p["escenas_regreso"]
    m.dia(28)
    assert m.elegir("progreso", sentido="regreso").json()["km"] == 1.0   # another return: only Dora's 1 km beyond the finish carries over
    assert m.cl["Ana"].get(f"/api/grupos/{m.gid}").json()["viaje"] == {"estado": "en_camino", "ruta": "Mérida", "sentido": "regreso"}



def test_peloton_y_monitos_traen_reloj_solo_con_subida_ok(web_ctx):
    from web.modelos import Subida
    m = Mundo(web_ctx, ("Ana", "Beto", "Gus"))
    with web_ctx.sesiones() as db:
        db.add(Subida(usuario_id=m.ids["Ana"], ok=True))
        db.add(Subida(usuario_id=m.ids["Beto"], ok=False))
        db.commit()
    p = _peloton(m, quien="Gus")
    assert [q["reloj"] for q in p["corredores"]] == [True, False, False]


def test_el_viaje_del_grupo_trae_el_pasaporte_de_quien_mira_y_solo_el_suyo(m):
    with m.ctx.sesiones() as db:
        db.add(Sello(usuario_id=m.ids["Ana"], pais="yucatan", ruta="izamal", clave="p", fecha=D(2026, 11, 1)))
        db.commit()
    ana, beto = m.ver("Ana").json()["pasaporte"], m.ver("Beto").json()["pasaporte"]
    assert set(ana) == {"total", "texto_total", "hojas", "orden"}
    assert ana["orden"] == ["yucatan/izamal/p"] and ana["total"] == 1
    assert beto["orden"] == [] and beto["total"] == 0


def test_pasaporte_la_ruta_ganada_con_el_grupo_no_repite_su_candado(m):
    m.elegir("progreso")
    with m.ctx.sesiones() as db:
        db.add(Sello(usuario_id=m.ids["Ana"], pais="yucatan", ruta="izamal", clave=f"g{m.gid}", fecha=D(2026, 11, 1)))
        db.commit()
    hoja = next(h for h in m.ver().json()["pasaporte"]["hojas"] if h["pais"] == "yucatan")
    izamal = [x for x in hoja["sellos"] if x["ruta"] == "izamal"]
    assert [(x["estado"], x["hecho"]) for x in izamal] == [("sello", True)]   # solo el sello del grupo, sin el candado de abajo
    assert hoja["cuenta"] == "1 de 7 destinos"   # cuenta destinos (como el sello de oro): el del grupo es uno solo, no un hueco más
    with m.ctx.sesiones() as db:   # ganada también en solitario: dos sellos, una sola ruta
        db.add(Sello(usuario_id=m.ids["Ana"], pais="yucatan", ruta="izamal", clave="p", fecha=D(2026, 11, 2)))
        db.commit()
    hoja2 = next(h for h in m.ver().json()["pasaporte"]["hojas"] if h["pais"] == "yucatan")
    assert hoja2["cuenta"] == hoja["cuenta"] and len([x for x in hoja2["sellos"] if x["ruta"] == "izamal"]) == 2


def test_cada_miembro_abre_su_tramo_con_su_propio_hoy(web_ctx):
    """Ana (Mérida) elige el lunes 23:00 de su hora (= martes 06:00 en Madrid): el tramo de Beto (Madrid) es del martes y su previo_km cuenta lo suyo del martes."""
    m = Mundo(web_ctx, ("Ana", "Beto"), unido=datetime(2026, 12, 30))   # joined «after» the clock: the week starts today
    with m.ctx.sesiones() as db:
        for n, zona in (("Ana", "America/Merida"), ("Beto", "Europe/Madrid")):
            db.add(Ajustes(usuario_id=m.ids[n], config={"perfil": {"zona_horaria": zona}}))
        db.commit()
    m.corre("Ana", 23, 3.0)    # lunes 23
    m.corre("Beto", 24, 5.0)   # martes 24
    m.corre("Beto", 23, 9.0)   # lunes 23: ya no es su hoy
    m.ctx.app.state.reloj = lambda: datetime(2026, 11, 24, 5, 0, tzinfo=timezone.utc)   # lunes 23:00 en Mérida, martes 06:00 en Madrid
    assert m.elegir("progreso").status_code == 200
    with m.ctx.sesiones() as db:
        t = {x.usuario_id: x for x in db.scalars(sa.select(ViajeTramo).where(ViajeTramo.usuario_id.is_not(None)))}
    assert (t[m.ids["Ana"]].desde, t[m.ids["Beto"]].desde) == (D(2026, 11, 23), D(2026, 11, 24))
    with m.ctx.sesiones() as db:   # tras abandonar, la siguiente elección descuenta lo ya hecho en el hoy de cada quien
        viaje_grupo.abandonar(db, m.gid, "progreso", D(2026, 11, 23))
        db.commit()
    assert m.elegir("progreso").status_code == 200
    with m.ctx.sesiones() as db:
        t = {x.usuario_id: x for x in db.scalars(sa.select(ViajeTramo).where(ViajeTramo.usuario_id.is_not(None), ViajeTramo.cerrado.is_(False)))}
    assert (t[m.ids["Ana"]].desde, t[m.ids["Ana"]].previo_km) == (D(2026, 11, 23), 3.0)
    assert (t[m.ids["Beto"]].desde, t[m.ids["Beto"]].previo_km) == (D(2026, 11, 24), 5.0)


# --- leftovers never complete the route they are applied to (simulation 2) ------------------------------------------------------------

def test_group_leftovers_larger_than_the_route_are_capped_and_the_rest_stays_saved(m):
    llegar(m)
    m.corre("Ana", 25, 90.0)
    m.dia(26)
    r = m.elegir("izamal").json()   # Izamal is 70 km: at least 10 % (7 km) must still be walked
    assert r["estado"] == "en_camino" and abs(r["km"] - 63.0) < 0.1
    with m.ctx.sesiones() as db:
        tr = list(db.scalars(sa.select(ViajeTramo).where(ViajeTramo.ruta == "izamal")))
        assert abs(sum(t.traido_km or 0 for t in tr) - 63.0) < 0.1
        guardado = sum(t.retenido_km or 0 for t in tr)
        assert guardado > 30   # 100+ km were left over: the rest is kept, not lost


def test_group_leftovers_smaller_than_the_route_are_all_used(m):
    llegar(m)   # leftovers: 3 + 10
    m.dia(26)
    r = m.elegir("izamal").json()
    assert abs(r["km"] - 13.0) < 0.1
    with m.ctx.sesiones() as db:
        assert sum(t.retenido_km or 0 for t in db.scalars(sa.select(ViajeTramo).where(ViajeTramo.ruta == "izamal"))) == 0


def test_group_kept_remainder_goes_to_the_following_route(m):
    llegar(m)
    m.corre("Ana", 25, 90.0)
    m.dia(26)
    m.elegir("izamal")
    r = m.elegir("progreso").json()   # leaves Izamal: its 63 km stay there, the kept remainder is offered to Progreso (35 km): capped again
    assert r["estado"] == "en_camino" and abs(r["km"] - 31.5) < 0.1


def test_choosing_a_group_route_writes_one_chat_line(m):
    from web.modelos import ChatMensaje
    m.elegir("progreso")
    m.elegir("progreso")   # nothing changes: no second line
    with m.ctx.sesiones() as db:
        lineas = list(db.scalars(sa.select(ChatMensaje).where(ChatMensaje.grupo_id == m.gid, ChatMensaje.dato["tipo"].as_string() == "ruta")))
        assert len(lineas) == 1 and lineas[0].autor_id == m.ids["Ana"] and lineas[0].dato["lugar"] == "Progreso"
    texto = m.cl["Ana"].get(f"/api/grupos/{m.gid}/chat").json()
    assert "Ana" in json.dumps(texto, ensure_ascii=False) and "eligió la ruta: Progreso" in json.dumps(texto, ensure_ascii=False)


# --- auto-start of the next group route (behaviour change, simulation 2) ---------------------------------------------------------------

def test_group_auto_start_after_three_full_days_once_with_one_chat_line(m):
    from web.modelos import ChatMensaje
    llegar(m, exacto=True)   # crosses on the 23rd
    m.dia(25)
    assert m.ver().json()["estado"] == "llego"
    m.dia(26)   # 3 days after: still waiting
    assert m.ver().json()["estado"] == "llego"
    m.dia(27)   # 4th day: three full days passed
    r = m.ver().json()
    assert r["estado"] == "en_camino" and r["ruta"]["id"] != "progreso"
    ruta = r["ruta"]["id"]
    assert m.ver().json()["ruta"]["id"] == ruta   # idempotent
    with m.ctx.sesiones() as db:
        lineas = list(db.scalars(sa.select(ChatMensaje).where(ChatMensaje.grupo_id == m.gid, ChatMensaje.dato["tipo"].as_string() == "ruta_auto")))
        assert len(lineas) == 1 and lineas[0].autor_id is None
        assert all(t.auto_inicio for t in db.scalars(sa.select(ViajeTramo).where(ViajeTramo.ruta == ruta)))
    texto = json.dumps(m.cl["Ana"].get(f"/api/grupos/{m.gid}/chat").json(), ensure_ascii=False)
    assert "El grupo llegó a Progreso y ya va rumbo a" in texto and "Cualquiera puede cambiar la ruta estos días" in texto


def test_group_never_chosen_or_abandoned_never_auto_starts(m):
    m.dia(30)
    assert m.ver().json()["estado"] == "sin_empezar"
    m.elegir("progreso")
    abandonar(m, "progreso")
    m.dia(29)
    assert m.ver().json()["estado"] in ("sin_ruta", "sin_empezar")


def test_group_change_of_an_auto_started_route_moves_all_its_km(m):
    llegar(m, exacto=True)
    m.dia(27)
    auto = m.ver().json()["ruta"]["id"]
    m.corre("Ana", 28, 6.0)
    m.dia(28)
    otra = "progreso" if auto != "progreso" else "izamal"
    r = m.elegir(otra).json()
    assert r["estado"] == "en_camino" and abs(r["km"] - 6.0) < 0.1
    por = {x["id"]: x for x in r["rutas"]}
    assert not por[auto].get("avance_km")


def test_group_auto_started_route_can_be_changed_by_any_member_directly(m):
    llegar(m, exacto=True)
    m.dia(27)
    r = m.ver("Beto").json()
    auto = r["ruta"]["id"]
    assert r["cambio"] is True and r["puede_elegir"] is True   # a plain member may change it during the window
    assert "abandon" not in m.cl["Beto"].get(f"/api/grupos/{m.gid}/viaje?pais=yucatan").json()["textos"]["mirando"]
    m.corre("Ana", 28, 6.0)
    m.dia(28)
    otra = "progreso" if auto != "progreso" else "izamal"
    assert m.elegir(otra, "Beto").status_code == 200
    n = m.ver("Beto").json()
    assert n["ruta"]["id"] == otra and "cambio" not in n and n["puede_elegir"] is False
    assert m.elegir(auto, "Carla").status_code == 403   # no longer auto-started: only the admin


def test_group_choosing_the_same_auto_started_route_confirms_it(m):
    llegar(m, exacto=True)
    m.dia(27)
    r = m.ver("Beto").json()
    auto, km = r["ruta"]["id"], r["km"]
    assert r["cambio"] is True
    assert m.elegir(auto, "Beto").status_code == 200   # «keep this one»
    n = m.ver("Beto").json()
    assert n["ruta"]["id"] == auto and "cambio" not in n and n["puede_elegir"] is False and abs(n["km"] - km) < 0.01
    with m.ctx.sesiones() as db:
        abiertos = [t for t in db.scalars(sa.select(ViajeTramo).where(ViajeTramo.ruta == auto)) if not t.cerrado]
        assert abiertos and not any(t.auto_inicio for t in abiertos)
    assert m.elegir(auto, "Carla").status_code == 403   # now a chosen trip: only the admin


def test_group_choosing_another_route_leaves_no_auto_mark(m):
    llegar(m, exacto=True)
    m.dia(27)
    auto = m.ver().json()["ruta"]["id"]
    otra = "progreso" if auto != "progreso" else "izamal"
    m.elegir(otra)
    with m.ctx.sesiones() as db:
        abiertos = [t for t in db.scalars(sa.select(ViajeTramo).where(ViajeTramo.ruta == otra)) if not t.cerrado]
        assert abiertos and not any(t.auto_inicio for t in abiertos)


def test_group_change_window_closes_after_a_week(m):
    llegar(m, exacto=True)
    m.dia(27)
    assert m.ver("Beto").json()["cambio"] is True
    m.ctx.app.state.reloj = lambda: datetime(2026, 12, 6, 18, 0, tzinfo=timezone.utc)   # 9 days after the auto start
    r = m.ver("Beto").json()
    assert "cambio" not in r and r["puede_elegir"] is False


# --- change mode: every number comes from the same place (simulation 3, day 8) ----------------------------------------------------------

def _auto_con_sobrantes(m):
    """Arrives with a big leftover (90 km after the finish), the system starts the next route on the 27th and the window to change it is open."""
    llegar(m)
    m.corre("Ana", 25, 90.0)
    m.dia(27)
    r = m.ver().json()
    assert r["estado"] == "en_camino" and r["cambio"] is True
    return r


def test_change_mode_rows_say_what_each_route_would_start_with_and_that_is_what_it_does(m):
    r = _auto_con_sobrantes(m)
    auto = r["ruta"]["id"]
    otras = [x for x in r["rutas"] if x["id"] != auto and not x["hecha"]]   # a finished route says so instead of promising km
    assert otras and all("llevaria" in x for x in otras)
    assert all("llevaria" not in x for x in r["rutas"] if x["hecha"])
    for x in otras:   # what the row promises is what choosing it gives: the km, the part kept saved and the km of the preview itself
        assert x["avance_km"] == x["llevaria"]["km"] and x["vista"]["km"] == x["llevaria"]["km"]
        assert x["llevaria"]["total"] == x["km"] and x["llevaria"]["casi"] == (x["llevaria"]["km"] >= 0.9 * x["km"])
    chica = min(otras, key=lambda x: x["km"])
    promesa = chica["llevaria"]
    n = m.elegir(chica["id"]).json()
    assert abs(n["km"] - promesa["km"]) < 0.1
    with m.ctx.sesiones() as db:
        guardado = sum(t.retenido_km or 0 for t in db.scalars(sa.select(ViajeTramo).where(ViajeTramo.ruta == chica["id"])))
    assert abs(guardado - promesa["guardados"]) < 0.1
    assert abs(sum(p["km"] for p in n["personas"]) + n["otros"]["km"] - n["km"]) < 0.11   # the shares add up to the group's km


def test_the_preview_changes_nothing(m):
    r = _auto_con_sobrantes(m)
    with m.ctx.sesiones() as db:
        antes = [(t.id, t.ruta, t.cerrado, t.traido_km, t.retenido_km, t.km_fijo) for t in db.scalars(sa.select(ViajeTramo).order_by(ViajeTramo.id))]
    m.ver()
    m.ver("Beto")
    with m.ctx.sesiones() as db:
        despues = [(t.id, t.ruta, t.cerrado, t.traido_km, t.retenido_km, t.km_fijo) for t in db.scalars(sa.select(ViajeTramo).order_by(ViajeTramo.id))]
    assert antes == despues and m.ver().json()["ruta"]["id"] == r["ruta"]["id"]


def test_change_mode_rows_also_come_when_the_picker_is_opened_with_the_country(m):
    auto = _auto_con_sobrantes(m)["ruta"]["id"]
    r = m.cl["Ana"].get(f"/api/grupos/{m.gid}/viaje?pais=yucatan").json()
    assert r["textos"]["mirando"] and all("llevaria" in x for x in r["rutas"] if x["id"] != auto and not x["hecha"])


def test_change_mode_texts_say_the_start_the_saved_remainder_and_almost_finished(m):
    r = _auto_con_sobrantes(m)
    por = {x["id"]: x["llevaria"] for x in r["rutas"] if "llevaria" in x}
    chica = min((x for x in r["rutas"] if "llevaria" in x), key=lambda x: x["km"])
    ll = por[chica["id"]]
    assert ll["casi"] is True and ll["texto"] == "Casi terminada"
    assert ll["detalle"].startswith("Empezarían con ") and "km quedan guardados para el siguiente." in ll["detalle"]
    assert ll["detalle"].endswith("Casi terminada con lo que trae el grupo.") and chica["vista"]["mini"] == ll["detalle"]
    grande = max((x for x in r["rutas"] if "llevaria" in x), key=lambda x: x["km"])["llevaria"]
    assert grande["casi"] is False and grande["texto"].startswith("Empiezan con ") and len(grande["texto"]) < 24 and "Casi" not in grande["detalle"]


def test_salir_y_volver_con_una_invitacion_nueva_recupera_la_parte_de_antes(m):
    """Sim6 B4: the leave warning says so: the km she had put in come back under her name; km made while out do not count."""
    m.elegir("progreso")
    m.corre("Carla", 21, 6.0)
    m.dia(22)
    m.post("Carla", f"/grupos/{m.gid}/salir")
    assert "Carla P" not in por_nombre(m.ver("Ana").json()) and m.ver("Ana").json()["otros"]["km"] == 6.0
    m.corre("Carla", 22, 9.0)   # out: does not count
    m.dia(23)
    assert post_grupos(m.cl["Carla"], f"/grupos/unirse/{liga(m.cl['Ana'], m.gid)}").status_code == 303
    m.corre("Carla", 24, 4.0)
    r = m.ver("Ana").json()
    assert por_nombre(r)["Carla P"]["km"] == 10.0 and r["otros"]["km"] == 0.0   # 6 from before + 4 after


def test_a_chosen_route_offers_the_visible_change_only_during_its_first_week_and_counts_active_people(m):
    """Sim6 B4: `cambiar_semana` (the card shows «Cambiar de ruta») for 7 days after the group chose; `n_personas` feeds the choose confirm."""
    assert "cambiar_semana" not in m.ver().json()   # no route yet
    r = m.elegir("progreso").json()
    assert r["cambiar_semana"] is True and r["n_personas"] == 3 and r["es_admin"] is True
    assert m.ver("Beto").json()["cambiar_semana"] is True and m.ver("Beto").json()["es_admin"] is False   # the others get the line saying who can
    m.post("Carla", f"/grupos/{m.gid}/pausar", pausado="1")
    assert m.ver().json()["n_personas"] == 2
    m.dia(20 + 8)
    assert "cambiar_semana" not in m.ver().json()


def test_auto_start_counts_as_carried_only_what_the_new_trip_really_carries(m, monkeypatch):
    """Sim6 B4 (item 12): km walked after the arrival but before this week's Monday are NOT carried into the next trip (`elegir`), so the
    figure that picks the recommended route must not count them either (it said 9.6 where the card said 7.6)."""
    from web import viaje_grupo
    llegar(m, exacto=True)       # crosses on the 23rd (a Monday)
    m.corre("Ana", 24, 5.0)      # after the arrival, last week for the day the trip auto-starts
    m.corre("Ana", 30, 2.0)      # this week (the 30th is the next Monday)
    vistos = []
    real = viaje_grupo.proxima_ruta
    monkeypatch.setattr(viaje_grupo, "proxima_ruta", lambda *a, **k: (vistos.append(a[-1]), real(*a, **k))[1])
    m.dia(30)
    assert m.ver().json()["estado"] == "en_camino"
    with m.ctx.sesiones() as db:
        carried = sum((t.traido_km or 0.0) + (t.retenido_km or 0.0) for t in db.scalars(sa.select(ViajeTramo).where(ViajeTramo.auto_inicio.is_(True))))
    assert vistos and abs(vistos[0] - carried) < 0.05 and abs(carried - 2.0) < 0.05


def test_group_auto_start_with_the_zone_finished(m, monkeypatch):
    """Every startable route of the zone is done: after the same days the trip goes on by itself in the next zone."""
    from web import viaje_grupo as vg
    llegar(m, exacto=True)   # crosses on the 23rd
    todas = {r["id"] for r in datos_viaje.cargar("yucatan")["rutas"]}
    monkeypatch.setattr(vg, "_terminadas", lambda tramos, sentido: todas)
    m.dia(26)
    assert m.ver().json()["estado"] == "llego"
    m.dia(27)
    r = m.ver().json()
    assert r["estado"] == "en_camino" and r["pais"]["id"] == "holanda"
