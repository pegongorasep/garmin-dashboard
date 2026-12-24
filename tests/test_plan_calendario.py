"""Repetir R3: `plan.calendario` (un cuadro por semana real), su privacidad y su dibujo."""
import copy
import json
import shutil
import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

import planes_v6
from ayudas import CONFIG, INI, cfg_de, fixture
from dashboard import build, semanal, validar
from dashboard.ajustes import normalizar_config
from web import plan_vivo

LUN = lambda i: INI + timedelta(weeks=i)   # noqa: E731
ZONA = ZoneInfo("America/Merida")
con_node = pytest.mark.skipif(not shutil.which("node"), reason="sin node")


def hoy_en(i, dias=2):
    return datetime.combine(LUN(i) + timedelta(days=dias), datetime.min.time(), tzinfo=ZONA)


def crudo_con(saltos=(), pausas=()):
    c = copy.deepcopy(CONFIG)
    c["corrida"] = {**(c.get("corrida") or {}), "saltos": list(saltos)}
    for p in pausas:
        c = plan_vivo.agregar_evento(c, "enfermedad", LUN(p).isoformat(), (LUN(p) + timedelta(days=6)).isoformat())
    return c


def salida(crudo, hoy, data=None):
    plan = planes_v6.generar(normalizar_config(CONFIG))
    cfg = cfg_de(crudo, hoy.date())
    return build.build(data or fixture(), plan_vivo.plan_efectivo(plan, cfg, hoy.date()), cfg, hoy)


def con_corrida(i, dia=1, minutos=25):
    data = fixture()
    f = (LUN(i) + timedelta(days=dia)).isoformat()
    data["activities"] = [{**data["activities"][0], "activityId": 7, "activityType": {"typeKey": "running"}, "startTimeLocal": f"{f} 18:00:00", "duration": minutos * 60.0}]
    return data


SALTO4 = [{"lunes": LUN(4).isoformat(), "semana": 4, "quita": []}]   # 1 2 3 4 | 4 5 6 ...


def test_sin_repetidas_no_hay_calendario():
    assert "calendario" not in salida(crudo_con(), hoy_en(3))["plan"]


def test_solo_pausas_no_hay_calendario():
    assert "calendario" not in salida(crudo_con(pausas=(1,)), hoy_en(4))["plan"]


def test_secuencia_orden_y_banderas():
    out = salida(crudo_con(SALTO4), hoy_en(5))["plan"]
    cal = out["calendario"]
    assert [x["n"] for x in cal][:7] == [1, 2, 3, 4, 4, 5, 6] and len(out["semanas"]) == 12 and len(cal) == 13
    assert [x["inicio"] for x in cal] == [LUN(i).isoformat() for i in range(13)]
    assert [x["repetida"] for x in cal][:6] == [False] * 4 + [True, False]
    assert [x["pasada"] for x in cal][:6] == [False, False, False, True, False, False]
    assert [x["actual"] for x in cal].index(True) == 5
    assert all(x["editable"] is (not x["pasada"]) for x in cal)
    assert out["calendario_titulo"] == "13 semanas · 1 repetida"


def test_avance_de_cada_vuelta_por_separado():
    hoy = hoy_en(5)
    cal = salida(crudo_con(SALTO4), hoy, con_corrida(3))["plan"]["calendario"]
    primera, segunda = cal[3], cal[4]
    assert primera["progreso"]["hechas"] == 1 and primera["minutos"] > 0 and primera["cumplimiento"]
    assert segunda["progreso"]["hechas"] == 0 and segunda["minutos"] == 0
    assert [e["estado"] for e in primera["estados"]].count("hecha") == 1
    assert all(e["estado"] == "no_hecha" for e in segunda["estados"])
    assert all("estados" not in x or x["estados"] for x in cal)


def test_futura_trae_sus_estados_pendientes_y_la_actual_no():
    cal = salida(crudo_con(SALTO4), hoy_en(3))["plan"]["calendario"]
    assert cal[3]["actual"] and "estados" not in cal[3]
    assert cal[4]["repetida"] and all(e["estado"] == "pendiente" for e in cal[4]["estados"])


def test_plan_semanas_no_cambia_con_el_calendario():
    plan = salida(crudo_con(SALTO4), hoy_en(5))["plan"]
    sin = {k: v for k, v in plan.items() if k not in ("calendario", "calendario_titulo")}
    assert len(sin["semanas"]) == 12 and [w["n"] for w in sin["semanas"]] == list(range(1, 13))


def test_pausa_no_deja_cuadro_ni_marca_repetida():
    crudo = crudo_con([{"lunes": LUN(5).isoformat(), "semana": 4, "quita": []}], pausas=(1,))
    cal = salida(crudo, hoy_en(6))["plan"]["calendario"]
    assert LUN(1).isoformat() not in [x["inicio"] for x in cal]
    assert [x["n"] for x in cal][:6] == [1, 2, 3, 4, 4, 5] and [x["repetida"] for x in cal][:6].count(True) == 1


def plan_de_carrera():
    cfg = {**CONFIG, "plan_semanas": 12}
    return planes_v6.generar(normalizar_config(cfg))


def test_quitada_en_su_lugar_sin_avance():
    plan = planes_v6.generar(normalizar_config(CONFIG))
    cfg = normalizar_config(CONFIG)
    cfg = {**cfg, "saltos": [{"lunes": LUN(4).isoformat(), "semana": 4, "quita": [9]}]}
    hoy = hoy_en(5)
    data = fixture()
    out = build.build(data, plan, cfg, hoy)["plan"]
    cal = out["calendario"]
    i = next(k for k, x in enumerate(cal) if x.get("quitada"))
    assert cal[i]["n"] == 9 and cal[i - 1]["n"] == 8 and cal[i + 1]["n"] == 10
    assert set(cal[i]) == {"n", "block", "kind", "etiqueta", "quitada", "sessions"} and cal[i]["sessions"] == []
    assert out["calendario_titulo"] == "12 semanas · 1 repetida · 1 quitada" and len(out["semanas"]) == 12
    assert validar.problemas(build.build(data, plan, cfg, hoy)) == []


def test_privacidad_del_calendario_en_el_perfil():
    out = salida(crudo_con(SALTO4), hoy_en(5), con_corrida(3))["plan"]
    con, sin = semanal.plan_visible(out, True), semanal.plan_visible(out, False)
    for v in (con, sin):
        txt = json.dumps(v)
        assert "inicio" not in {k for x in v["calendario"] for k in x} and "por_lunes" not in txt and "editable" not in txt
        assert v["calendario_titulo"] == "13 semanas · 1 repetida"
        assert not {"marcas_det", "faltan"} & {k for x in v["calendario"] for k in x}
        assert [x["repetida"] for x in v["calendario"]][:5] == [False] * 4 + [True]
    avance = {"progreso", "cumplimiento", "estados", "minutos", "km", "plan_km"}
    assert avance & {k for x in con["calendario"] for k in x}
    assert not avance & {k for x in sin["calendario"] for k in x if k != "plan_km"}


def test_perfil_sin_calendario_no_lo_inventa():
    out = salida(crudo_con(), hoy_en(3))["plan"]
    assert "calendario" not in semanal.plan_visible(out, True)


def test_validar_revisa_el_km_del_calendario():
    out = salida(crudo_con(SALTO4), hoy_en(3))
    assert validar.problemas(out) == []
    out["plan"]["calendario"][5]["plan_km"] = "4:30 /km"
    assert any("plan_km" in p for p in validar.problemas(out))


# --- el dibujo (node, DOM mínimo) ---

DOM = (Path(__file__).parent / "test_sitio_arte.py").read_text(encoding="utf-8").split('DOM = """')[1].split('"""')[0]
SITE = Path(__file__).resolve().parent.parent / "site"


def _tarjeta(plan, opciones="{}"):
    fuente = "".join((SITE / f).read_text(encoding="utf-8") for f in ("base.js", "iconos.js", "componentes.js", "componentes_nav.js", "componentes_datos.js", "componentes_grupo.js", "componentes_chat.js", "arte.js"))
    extra = """
Object.assign(TEXTOS, { "sitio.plan.aria": "S{n}{act}" });
Nodo.prototype.querySelectorAll = () => [];
const ui = () => ({}); const REPINTAR_UNIDAD = []; let unidad = "min";
const selectorUnidad = () => h("span", {}); const textoVolumen = () => ""; const filaSesion = (s) => h("div", { class: "fila-ses" });
const cuerpoPlan = () => []; const ligaPorque = () => null; const fechaLarga = (x) => x; const fechaCorta = (x) => x;
"""
    js = (SITE / "vista_plan.js").read_text(encoding="utf-8")
    cola = f"""
const plan = {json.dumps(plan)};
const c = tarjetaPlan(plan, {opciones});
const botones = todos(c).filter((n) => n.tag === "button" && (n.attrs.class || "").startsWith("sem "));
console.log(JSON.stringify({{ botones: botones.map((b) => ({{ pressed: b.attrs["aria-pressed"], clase: b.attrs.class, label: b.attrs["aria-label"],
  rep: todos(b).filter((n) => (n.attrs || {{}}).class === "sem-rep").map((n) => (n.hijos[0] || {{}}).texto) }})),
  bloques: todos(c).filter((n) => (n.attrs || {{}}).class === "bloque").length,
  textos: todos(c).map((n) => n.texto).filter(Boolean) }}));
"""
    r = subprocess.run(["node"], input=DOM + fuente + extra + js + cola, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-600:]
    return json.loads(r.stdout)


def _w(n, block, **extra):
    return {"n": n, "block": block, "kind": "carga", "etiqueta": "carga", "sessions": [], **extra}


@con_node
def test_dibujo_con_calendario_y_sin_el():
    sin = {"semanas": [_w(i, 1 + i // 3) for i in range(1, 7)], "largo": 6, "semana_actual": 2, "bloques": [1, 2, 3]}
    r = _tarjeta(sin)
    assert len(r["botones"]) == 6 and r["botones"][1]["pressed"] == "true" and all(b["rep"] == [] for b in r["botones"])
    cal = [_w(1, 1, inicio="2026-01-05"), _w(2, 1, inicio="2026-01-12"), _w(2, 1, inicio="2026-01-19", repetida=True, actual=True),
           _w(3, 2, inicio="2026-01-26", repetida=False), _w(4, 2, quitada=True)]
    r = _tarjeta({**sin, "semanas": sin["semanas"][:4], "calendario": cal, "calendario_titulo": "5 semanas · 1 repetida"})
    assert len(r["botones"]) == 5 and r["bloques"] == 2
    assert [b["pressed"] for b in r["botones"]] == ["false", "false", "true", "false", "false"]   # abre en la semana real de hoy
    assert [b["rep"] for b in r["botones"]] == [[" "], [" "], ["↻"], [" "], [" "]]   # la ranura siempre existe
    assert "sitio.plan.rep_aria" in r["botones"][2]["label"] and "sitio.plan.quitada_aria" in r["botones"][4]["label"]
    assert "quitada" in r["botones"][4]["clase"]
    assert "5 semanas · 1 repetida" in r["textos"] and not any("sitio.plan.repetidas" in t for t in r["textos"])


@con_node
def test_a_week_spent_by_a_pause_says_so_in_the_plan_list():
    semanas = [_w(1, 1), _w(2, 1, pausada=True), _w(3, 1)]
    r = _tarjeta({"semanas": semanas, "largo": 3, "semana_actual": 1, "bloques": [1]})
    assert "sitio.plan.pausada" in r["botones"][1]["label"] and "sitio.plan.pausada" not in r["botones"][0]["label"]
    assert r["textos"].count("sitio.plan.pausada") == 1   # the tag takes the place of the kind label of that week only


@con_node
def test_dibujo_elige_por_inicio_y_el_bloque_se_corta():
    cal = [_w(1, 1, inicio="a"), _w(2, 1, inicio="b"), _w(3, 2, inicio="c"), _w(2, 1, inicio="d", repetida=True), _w(3, 2, inicio="e", repetida=True)]
    r = _tarjeta({"semanas": [_w(1, 1), _w(2, 1), _w(3, 2)], "largo": 3, "calendario": cal}, '{ sel: "d" }')
    assert [b["pressed"] for b in r["botones"]] == ["false"] * 3 + ["true", "false"]
    assert r["bloques"] == 4   # Bloque 1, 2, 1, 2
    r = _tarjeta({"semanas": [_w(1, 1)], "largo": 1, "calendario": [_w(1, 1, inicio="a"), _w(1, 1, quitada=True)]}, '{ sel: "#1" }')
    assert [b["pressed"] for b in r["botones"]] == ["false", "true"]


@con_node
def test_la_vista_previa_abre_en_la_semana_nueva():
    cal = [_w(1, 1, inicio="a"), _w(2, 1, inicio="b", actual=True), _w(2, 1, inicio="c", repetida=True), _w(3, 1, inicio="d")]
    fuente = (SITE / "vista_plan.js").read_text(encoding="utf-8")
    assert "seleccionNueva(resp.plan)" in fuente
    js = fuente[fuente.index("function seleccionNueva"):fuente.index("/** La tarjeta de la pestaña Plan:")]
    r = subprocess.run(["node"], input=js + f"console.log(JSON.stringify([seleccionNueva({{calendario: {json.dumps(cal)}}}), seleccionNueva({{}})]))",
                       capture_output=True, text=True, check=True)
    assert json.loads(r.stdout) == ["c", None]
