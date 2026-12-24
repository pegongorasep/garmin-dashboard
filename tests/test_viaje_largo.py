"""Levels and trip length (docs/PLAN_NIVELES_RUTAS.md F1): the same seven levels in every region zone, stops in proportion, and the length of a
trip fixed when it starts (group: km per person x everybody in the group then)."""
from datetime import date

import pytest
import sqlalchemy as sa

import viaje as datos_viaje
from web import viaje_estado, viaje_grupo, viaje_largo
from web.modelos import MiembroGrupo, ViajeTramo
from ayudas import listo
from test_web_viaje_grupo import Mundo

D = date
REGIONES = ("yucatan", "holanda")
PERSONAL, GRUPO = [30, 40, 50, 60, 80, 100, 200], [30, 40, 50, 60, 80, 100, 120]
CAMINANDO, CAMINANDO_GRUPO = [8, 10, 12, 15, 20, 25, 50], [8, 10, 12, 15, 20, 25, 30]
ESCALERA = {"yucatan": ["progreso", "izamal", "chichen", "campeche", "cancun", "bacalar", "vuelta"],
            "holanda": ["keukenhof", "kinderdijk", "amsterdam", "giethoorn", "maastricht", "groninga", "vuelta_holanda"]}


@pytest.mark.parametrize("zona", REGIONES)
def test_siete_niveles_iguales_con_la_tabla_de_km(zona):
    d = datos_viaje.cargar(zona)
    for clave, correr, caminar in (("rutas", PERSONAL, CAMINANDO), ("grupo", GRUPO, CAMINANDO_GRUPO)):
        rutas = sorted(d[clave], key=lambda r: r["nivel"])
        assert [r["id"] for r in rutas] == ESCALERA[zona] and [r["nivel"] for r in rutas] == list(range(1, 8))
        assert [r["km"] for r in rutas] == correr
        assert [r["km"] for r in sorted(d[clave + "_caminata"], key=lambda r: r["nivel"])] == caminar   # the table, not «a quarter»


@pytest.mark.parametrize("zona", REGIONES)
def test_el_grupo_tiene_las_mismas_paradas_que_la_personal_en_proporcion(zona):
    d = datos_viaje.cargar(zona)
    personales = {r["id"]: r for r in d["rutas"]}
    for g in d["grupo"]:
        p = personales[g["id"]]
        assert [x["id"] for x in g["paradas"]] == [x["id"] for x in p["paradas"]]
        assert g["nombre"] == p["nombre"] and g["dato"] == p["dato"]


@pytest.mark.parametrize("zona", datos_viaje.PAISES)
@pytest.mark.parametrize("version", ("", "_caminata"))
def test_las_paradas_en_proporcion_nunca_empatan_ni_se_desordenan(zona, version):
    d = datos_viaje.cargar(zona)
    for clave in ("rutas", "grupo"):
        for r in d[clave + version]:
            for personas in range(1, 7):
                escalada = datos_viaje.escalar_ruta(r, r["km"] * personas)
                kms = [p["km"] for p in escalada["paradas"]]
                assert escalada["km"] == kms[-1] and kms[-1] >= r["km"] * personas - 1e-9, (r["id"], personas)
                assert all(a < b for a, b in zip(kms, kms[1:])) and kms[0] > 0, (r["id"], personas, kms)
                assert [p["id"] for p in escalada["paradas"]] == [p["id"] for p in r["paradas"]]


def test_el_camino_personal_no_cambia_y_su_ruta_de_grupo_vale_100_por_persona():
    d = datos_viaje.cargar("camino_primitivo")
    assert {r["id"]: r["km"] for r in d["rutas"]} == {"salas": 47, "pola_allande": 94, "grandas": 131, "lugo": 212, "santiago": 313, "fisterra": 400}
    assert all(r["nivel"] is None for r in d["rutas"] + d["grupo"])   # outside the ladder: nothing to unlock
    assert [r["km"] for r in d["rutas_caminata"]] == [10, 25, 35, 55, 80, 100]   # a quarter, rounded, as always
    assert [(r["id"], r["km"]) for r in d["grupo"]] == [("santiago", 100)]
    assert [(r["id"], r["km"]) for r in d["grupo_caminata"]] == [("santiago__caminata", 25)]
    assert [p["id"] for p in d["grupo"][0]["paradas"]] == [p["id"] for p in d["rutas"][4]["paradas"]]


def test_la_escalera_se_valida():
    d = datos_viaje.cargar("yucatan")
    crudo = {"pais": "x", "inicio": ["a", "A", 0, 0, "a"], "costa": [], "tipo": "region"}
    ruta = lambda i, nivel, **k: {"id": i, "km": 20, "nivel": nivel, "caminata": 5, "paradas": [["p", "P", 0, 0, 10, "a"], ["q", "Q", 0, 0, 20, "a"]], **k}  # noqa: E731
    mala = [ruta(f"r{i}", i + 1) for i in range(6)]
    with pytest.raises(datos_viaje.ViajeError, match="niveles"):
        datos_viaje.validar({**crudo, "rutas": mala, "grupo": mala}, "x")
    with pytest.raises(datos_viaje.ViajeError, match="caminata"):
        datos_viaje.validar({**crudo, "rutas": [{**ruta("r", 1), "caminata": None}], "grupo": [ruta("r", 1)]}, "x")
    assert d["tipo"] == "region"


def test_ruta_en_mide_lo_que_dice_el_viaje_y_los_viejos_lo_que_decian():
    nueva = viaje_largo.ruta_en("yucatan", "cancun", 320.0, True)
    assert nueva["km"] == 320 and [p["id"] for p in nueva["paradas"]] == ["chichen_itza", "valladolid", "cancun"]
    assert viaje_largo.ruta_en("yucatan", "cancun", None, True)["km"] == 310   # started before the levels
    assert viaje_largo.ruta_en("yucatan", "cancun__caminata", None, True)["km"] == 80
    assert viaje_largo.ruta_en("yucatan", "cancun__caminata", 80.0, True)["km"] == 80
    assert viaje_largo.ruta_en("camino_primitivo", "fisterra", None, True)["km"] == 400   # a personal route a group picks keeps its own


def test_un_viaje_personal_nuevo_guarda_su_largo(web_ctx):
    uid, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:
        viaje_estado.empezar(db, db.get(viaje_estado.Usuario, uid), "yucatan", "cancun", D(2026, 11, 25))
        viaje_estado.abandonar(db, db.get(viaje_estado.Usuario, uid), "cancun", D(2026, 11, 25))
        viaje_estado.elegir(db, db.get(viaje_estado.Usuario, uid), "izamal__caminata", D(2026, 11, 25))
        assert [(t.ruta, t.km_ruta) for t in db.scalars(sa.select(ViajeTramo).order_by(ViajeTramo.id))] == [("cancun", 80.0), ("izamal__caminata", 10.0)]


def tramos(m):
    with m.ctx.sesiones() as db:
        return [(t.usuario_id, t.ruta, t.km_ruta) for t in db.scalars(sa.select(ViajeTramo).order_by(ViajeTramo.id))]


def test_un_viaje_de_grupo_mide_km_por_persona_por_todos_al_empezar(web_ctx):
    m = Mundo(web_ctx, nombres=("Ana", "Beto", "Carla", "Dora"))
    with m.ctx.sesiones() as db:   # a paused member counts too: «everybody in the group»
        db.execute(sa.update(MiembroGrupo).where(MiembroGrupo.usuario_id == m.ids["Dora"]).values(pausado=True))
        db.commit()
    assert m.elegir("cancun").status_code == 200
    assert {km for _, _, km in tramos(m)} == {320.0}   # 4 x 80
    d = m.ver().json()
    assert d["ruta"]["km"] == 320 and d["km"] == 0 and d["faltan"] == 320


def test_entrar_o_salir_no_mueven_el_viaje_en_curso_y_todos_los_km_suman(web_ctx):
    m = Mundo(web_ctx, nombres=("Ana", "Beto"))
    m.elegir("chichen")   # 2 people: 2 x 50 = 100
    m.corre("Ana", 21, 30)
    with m.ctx.sesiones() as db:
        m.nuevo(db, "Carla")
        viaje_grupo.entra(db, m.gid, m.ids["Carla"], D(2026, 11, 22))
        db.commit()
    assert m.ver().json()["ruta"]["km"] == 100
    m.corre("Carla", 23, 25)
    with m.ctx.sesiones() as db:   # somebody leaves: the km already done stay, the trip stays
        viaje_grupo.cierra(db, m.gid, m.ids["Beto"])
        db.execute(sa.delete(MiembroGrupo).where(MiembroGrupo.usuario_id == m.ids["Beto"]))
        db.commit()
    d = m.ver().json()
    assert d["ruta"]["km"] == 100 and d["km"] == 55 and d["estado"] == "en_camino"
    assert {km for _, _, km in tramos(m)} == {100.0}
    m.corre("Ana", 24, 50)
    assert m.ver().json()["estado"] == "llego"
    m.elegir("chichen")   # the next trip counts the group as it is now: 2 people (Beto left, Carla joined)
    assert {km for _, _, km in tramos(m)[-2:]} == {100.0}
    with m.ctx.sesiones() as db:
        m.nuevo(db, "Dora")
        db.commit()
    m.elegir("izamal")
    assert tramos(m)[-1][2] == 120.0   # 3 people now: 3 x 40


def test_un_grupo_de_uno_mide_lo_de_una_persona_y_caminando_usa_la_tabla(web_ctx):
    m = Mundo(web_ctx, nombres=("Ana",))
    m.elegir("bacalar__caminata")
    assert tramos(m) == [(m.ids["Ana"], "bacalar__caminata", 25.0)]
    assert viaje_grupo.km_del_viaje("yucatan", "vuelta__caminata", 4) == 120.0 and viaje_grupo.km_del_viaje("yucatan", "vuelta", 0) == 120.0


def test_la_ruta_que_se_deja_a_medias_conserva_su_largo_al_volver(web_ctx):
    m = Mundo(web_ctx, nombres=("Ana", "Beto"))
    m.elegir("cancun")   # 160
    m.corre("Ana", 21, 40)
    m.elegir("izamal")
    with m.ctx.sesiones() as db:
        m.nuevo(db, "Carla")
        db.commit()
    m.elegir("cancun")   # comes back to the lap in progress: what was walked there belongs to the trip that was 160
    assert {(r, km) for _, r, km in tramos(m)[-3:]} == {("cancun", 160.0)}   # all three, the newcomer too
    d = m.ver().json()
    assert d["ruta"]["km"] == 160 and d["km"] == 40


# --- F2: what the picker says --------------------------------------------------------------------------------------------------

def fila(m, ruta_id, quien="Ana"):
    return next(r for r in m.ver(quien).json()["rutas"] if r["id"] == ruta_id)


@pytest.mark.parametrize("nombres,total,personas", [(("Ana", "Beto"), 160, 2), (("Ana", "Beto", "Carla", "Dora"), 320, 4)])
def test_la_fila_del_grupo_dice_la_cuenta_antes_de_confirmar(web_ctx, nombres, total, personas):
    m = Mundo(web_ctx, nombres=nombres)
    r = fila(m, "cancun")
    assert r["km"] == total and r["nivel"] == 5 and r["locked"] is False
    assert r["detalle"].startswith(f"{total} km: 80 km por cada una de las {personas} personas")
    assert r["vista"]["linea"] == r["detalle"]
    caminando = r["versiones"]["caminar"]["linea"]   # the other version says its own count (the table: 20 km each)
    assert caminando.startswith(f"{20 * personas} km: 20 km por cada una de las {personas} personas") and r["versiones"]["caminar"]["km"] == 20 * personas


def test_un_grupo_de_uno_no_dice_cuenta(web_ctx):
    m = Mundo(web_ctx, nombres=("Ana",))
    r = fila(m, "cancun")
    assert r["km"] == 80 and r["detalle"].startswith("80 km") and "por cada una" not in r["detalle"]


def test_la_ruta_en_curso_no_cambia_al_entrar_alguien_pero_las_demas_filas_ya_cuentan_a_la_persona_nueva(web_ctx):
    m = Mundo(web_ctx, nombres=("Ana", "Beto"))
    m.elegir("cancun")
    with m.ctx.sesiones() as db:
        m.nuevo(db, "Carla")
        viaje_grupo.entra(db, m.gid, m.ids["Carla"], D(2026, 11, 22))
        db.commit()
    assert fila(m, "cancun")["km"] == 160 and fila(m, "cancun")["detalle"].startswith("160 km: 80 km por cada una de las 2 personas")
    assert fila(m, "izamal")["km"] == 120   # the next trip would count the three
    assert m.ver().json()["ruta"]["km"] == 160


def test_el_viaje_personal_trae_el_nivel_de_cada_ruta(web_ctx):
    uid, cl = listo(web_ctx)
    filas = cl.get("/api/viaje").json()["rutas"]
    assert [(r["id"], r["nivel"], r["km"], r["locked"]) for r in filas] == [
        ("progreso", 1, 30, False), ("izamal", 2, 40, False), ("chichen", 3, 50, False), ("campeche", 4, 60, False),
        ("cancun", 5, 80, False), ("bacalar", 6, 100, False), ("vuelta", 7, 200, False)]
