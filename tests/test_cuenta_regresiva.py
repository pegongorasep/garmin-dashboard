"""F1: cuenta regresiva de la carrera (Python: qué carrera y cuándo crece; node: lo que pinta Hoy)."""
import json
import shutil
from datetime import date

import pytest

from dashboard import validar
from dashboard.cuenta_regresiva import cuenta_regresiva
from test_sitio_arte import SITE, _node

HOY = date(2026, 11, 25)   # miércoles


def metas(*fechas):
    return {"metas": [{"fecha": f, "nombre": f"Carrera {i}"} for i, f in enumerate(fechas)]}


def semana(pendientes, fin="2026-11-29", plan=True, estado="actual"):
    return {"estado": estado, "fin": fin, "plan": {"total": 3} if plan else None,
            "sesiones": [{"estado": "pendiente"}] * pendientes + [{"estado": "hecha"}]}


def test_mas_de_7_dias_es_renglon_sin_quedan():
    r = cuenta_regresiva(HOY, metas("2026-12-20"), semanas=[semana(2)])
    assert r == {"nombre": "Carrera 0", "fecha": "2026-12-20", "dias": 25, "modo": "renglon"}


def test_siete_dias_es_tarjeta_y_en_otra_semana_no_dice_cuantas_quedan():
    r = cuenta_regresiva(HOY, metas("2026-12-02"), semanas=[semana(2)])
    assert (r["dias"], r["modo"]) == (7, "tarjeta") and "quedan" not in r


def test_quedan_la_de_paso_no_cuenta_como_sesion_y_la_del_plan_no_esta_en_el_plan():
    r = cuenta_regresiva(HOY, metas("2026-11-29"), semanas=[semana(3)])
    assert (r["dias"], r["modo"], r["quedan"]) == (4, "tarjeta", 3)
    de_paso = {"metas": [{"fecha": "2026-11-29", "nombre": "x", "de_paso": True}]}
    assert cuenta_regresiva(HOY, de_paso, semanas=[semana(3)])["quedan"] == 2
    assert "quedan" not in cuenta_regresiva(HOY, de_paso, semanas=[semana(1)])


def test_un_dia_y_hoy_son_tarjeta_sin_quedan():
    assert cuenta_regresiva(HOY, metas("2026-11-26"), semanas=[semana(2)]) == {"nombre": "Carrera 0", "fecha": "2026-11-26", "dias": 1, "modo": "tarjeta"}
    r = cuenta_regresiva(HOY, metas("2026-11-25"), semanas=[semana(2)])
    assert (r["dias"], r["modo"]) == (0, "tarjeta") and "quedan" not in r


def test_detectada_se_esconde_y_toca_la_siguiente():
    detectada = [{"fecha": "2026-11-25"}]
    assert cuenta_regresiva(HOY, metas("2026-11-25"), detectada) is None
    r = cuenta_regresiva(HOY, metas("2026-11-25", "2026-12-20"), detectada)
    assert (r["nombre"], r["dias"]) == ("Carrera 1", 25)
    # sin corrida marcada ese día, la carrera de hoy sigue a la vista (aún no sube la corrida)
    assert cuenta_regresiva(HOY, metas("2026-11-25"), [{"fecha": "2026-11-20"}])["dias"] == 0


def test_pasada_no_sale():
    assert cuenta_regresiva(HOY, metas("2026-11-24")) is None


def test_dos_carreras_gana_la_mas_proxima_y_meta_y_evento_del_mismo_dia_son_una():
    r = cuenta_regresiva(HOY, metas("2027-01-10", "2026-12-13"))
    assert r["fecha"] == "2026-12-13"
    r = cuenta_regresiva(HOY, {"metas": [{"fecha": "2026-12-13", "nombre": "A"}, {"fecha": "2026-12-13", "nombre": "A"}]})
    assert r["fecha"] == "2026-12-13" and r["dias"] == 18


def test_sin_plan_sin_metas_y_datos_raros_no_truenan():
    assert cuenta_regresiva(HOY, {}) is None and cuenta_regresiva(HOY, {"metas": []}) is None
    r = cuenta_regresiva(HOY, metas("2026-11-28"), semanas=[], idx=3)
    assert r["modo"] == "tarjeta" and "quedan" not in r
    for s in (semana(2, plan=False), semana(2, estado="futura"), None):
        assert "quedan" not in cuenta_regresiva(HOY, metas("2026-11-28"), semanas=[s])


def test_validar_acepta_la_clave_y_el_nombre_de_la_persona():
    assert "cuenta_regresiva" in validar.CLAVES




# --- lo que pinta Hoy (node) ---
con_node = pytest.mark.skipif(not shutil.which("node"), reason="sin node")


def pintar(c, coach=False):
    src = (SITE / "app.js").read_text(encoding="utf-8")
    fuente = src[src.index("function cuentaRegresiva("):src.index("function recordatorioCorrida(")]
    stubs = """
const ui = () => ({ coach: %s, plan_url: "/plan/acciones" }); const deCoach = () => (ui().coach ? "coach_" : "");
const fechaLarga = (f) => "L:" + f; globalThis.T = (k, v) => k + (v ? JSON.stringify(v) : "");
const texto = (n) => n.texto !== undefined ? n.texto : (n.hijos || []).map(texto).join("|");
""" % json.dumps(coach)
    return _node(stubs + fuente + """
const d = %s; const x = cuentaRegresiva(d);
console.log(JSON.stringify(x && { clase: x.attrs.class, href: x.attrs.href, texto: texto(x) }));
""" % json.dumps({"cuenta_regresiva": c}))


@con_node
def test_renglon_y_tarjeta_con_sus_textos():
    r = pintar({"nombre": "10K", "fecha": "2027-01-10", "dias": 30, "modo": "renglon"})
    assert "cuenta-renglon" in r["clase"] and r["href"] == "#plan"
    assert r["texto"].endswith('10K|sitio.cr.faltan_n{"n":30}|L:2027-01-10')
    r = pintar({"nombre": "10K", "fecha": "2027-01-10", "dias": 5, "modo": "tarjeta", "quedan": 2})
    assert "cuenta-tarjeta" in r["clase"] and 'sitio.cr.faltan_n{"n":5}' in r["texto"] and 'sitio.cr.quedan_n{"n":2}' in r["texto"]
    assert "sitio.cr.quedan_1" in pintar({"nombre": "x", "fecha": "2027-01-10", "dias": 3, "modo": "tarjeta", "quedan": 1})["texto"]
    assert "quedan" not in pintar({"nombre": "x", "fecha": "2027-01-10", "dias": 3, "modo": "tarjeta"})["texto"]
    assert "sitio.cr.faltan_1" in pintar({"nombre": "x", "fecha": "2027-01-10", "dias": 1, "modo": "tarjeta"})["texto"]
    assert 'sitio.cr.manana{"nombre":"x"}' in pintar({"nombre": "x", "fecha": "2027-01-10", "dias": 1, "modo": "tarjeta"})["texto"]
    assert 'sitio.cr.hoy{"nombre":"x"}' in pintar({"nombre": "x", "fecha": "2027-01-10", "dias": 0, "modo": "tarjeta"})["texto"]


@con_node
def test_coach_usa_sus_textos_y_tambien_abre_la_pestana_plan():
    r = pintar({"nombre": "x", "fecha": "2027-01-10", "dias": 4, "modo": "tarjeta", "quedan": 2}, coach=True)
    assert r["href"] == "#plan" and "sitio.cr.coach_quedan_n" in r["texto"]
    assert "sitio.cr.coach_hoy" in pintar({"nombre": "x", "fecha": "2027-01-10", "dias": 0, "modo": "tarjeta"}, coach=True)["texto"]


@con_node
def test_el_nombre_es_texto_nunca_html_y_sin_la_clave_no_hay_nada():
    sucio = "<img src=x onerror=alert(1)>"
    r = pintar({"nombre": sucio, "fecha": "2027-01-10", "dias": 30, "modo": "renglon"})
    assert sucio in r["texto"]   # llega como nodo de texto, no se interpreta
    assert pintar(None) is None
    assert pintar({"fecha": "2027-01-10"}) is None   # datos a medias
    src = (SITE / "app.js").read_text(encoding="utf-8") + "".join((SITE / f"componentes{part}.js").read_text(encoding="utf-8") for part in ("", "_nav", "_datos", "_grupo", "_chat"))
    assert "innerHTML" not in src[src.index("const cuentaRegresiva"):src.index("const cuentaRegresiva") + 900]


def test_build_de_punta_a_punta_con_meta_y_sin_ella_pasa_validar():
    from test_build import AHORA, CONFIG_FIXTURE, ROOT, fixture
    from dashboard import build
    plan = build.load(ROOT / "plan" / "plan.example.json")
    hoy = AHORA.date()
    sin = build.build(fixture(), plan, {**CONFIG_FIXTURE, "metas": []}, AHORA)
    assert "cuenta_regresiva" not in sin and validar.problemas(sin) == []
    nombre = "<b>10K</b> de Mérida"
    meta = {"id": "m1", "tipo": "carrera", "fecha": (hoy.replace(year=hoy.year + 1)).isoformat(), "distancia_km": 10, "nombre": nombre,
            "en_plan": False, "de_paso": False}
    con = build.build(fixture(), plan, {**CONFIG_FIXTURE, "metas": [meta]}, AHORA)
    assert con["cuenta_regresiva"]["nombre"] == nombre and con["cuenta_regresiva"]["modo"] == "renglon"
    assert validar.problemas(con) == []
