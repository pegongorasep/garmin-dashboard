"""G6b: zonas de color (tira arriba de la barra) y «Normal» en cada barra de la hoja InBody, báscula en la composición y renglón del historial."""
import json
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from dashboard.metricas.inbody import composicion, hoja_inbody
from web import cambios

SITE = Path(__file__).resolve().parent.parent / "site"
BASE = {"fecha": "2026-11-13", "peso_kg": 93.5, "pgc": 27.1, "mme_kg": 40.0, "masa_grasa_kg": 25.3, "imc": 28.0, "bascula": "inbody120",
        "pct": {"peso_kg": 120, "mme_kg": 115, "masa_grasa_kg": 170},
        "rangos": {"peso_kg": [59.9, 81.1], "mme_kg": [32, 39], "pgc": [10, 20]}}


def filas(med):
    h = hoja_inbody(med)
    return {f["id"]: f for f in [*h["musculo_grasa"], *h["obesidad"]]}


def test_colores_por_fila_y_alto_bueno_en_mme():
    f = filas(BASE)
    assert f["peso"]["colores"] == ["aviso", "bien", "mal"] and f["peso"]["zona"] == "alto" and f["peso"]["zona_color"] == "mal"
    assert f["mme"]["colores"] == ["aviso", "bien", "fuerte"] and f["mme"]["alto_bueno"] and f["mme"]["zona"] == "alto" and f["mme"]["zona_color"] == "fuerte"
    assert f["masa_grasa"]["zona_color"] == "mal" and "alto_bueno" not in f["peso"]


def test_texto_normal_en_kg_o_en_porcentaje():
    f = filas(BASE)
    assert f["peso"]["normal_txt"] == "Normal: 59.9 – 81.1 kg"          # rango personal, en su unidad
    assert f["pgc"]["normal_txt"] == "Normal: 10 – 20 %"
    assert f["imc"]["normal_txt"] == "Normal: 18.5 – 25"                # sin unidad
    sin = filas({k: v for k, v in BASE.items() if k != "rangos"})
    assert sin["peso"]["normal_txt"] == "Normal: 85 – 115 % de tu estándar"   # sin rango personal: la regla
    assert sin["pgc"]["normal_txt"] == "" and "colores" not in sin["pgc"]      # sin ningún rango: sin renglón ni zonas


def test_bascula_en_mediciones_y_marca_de_cambio():
    meds = [{**BASE, "fecha": "2026-10-01", "bascula": "generica"}, {**BASE, "fecha": "2026-11-01", "bascula": "inbody120"},
            {**BASE, "fecha": "2026-11-13", "bascula": "inbody120"}, {**BASE, "fecha": "2026-11-20", "bascula": "no_reconocida"}]
    c = composicion({"mediciones": meds})
    assert [x.get("bascula") for x in c["mediciones"]] == [None, "InBody 120", "InBody 120", None]
    assert [bool(x.get("cambia_bascula")) for x in c["historial"]] == [False, True, False, True]
    assert c["historial"][1]["bascula"] == "InBody 120"
    assert hoja_inbody(meds[1])["bascula"] == "InBody 120" and "bascula" not in hoja_inbody(meds[0])
    d = {"composicion": c}
    assert "origen" not in json.dumps(d) and "rangos" not in json.dumps(d["composicion"]["mediciones"])


def _c(antes, despues):
    return cambios.resumen(SimpleNamespace(antes={"inbody": antes}, despues={"inbody": despues}))


def test_historial_de_inbody_en_un_renglon():
    a = {"fecha": "2026-11-13", "peso_kg": 93.8, "pgc": 25, "mme_kg": 40, "masa_grasa_kg": 20}
    assert _c([a], [{**a, "peso_kg": 93.5, "pgc": 24, "mme_kg": 41, "masa_grasa_kg": 19}]) == ["InBody 13 nov 2026: peso 93.8 → 93.5 y 3 datos más"]
    assert _c([], [a]) == ["InBody 13 nov 2026: medición nueva"]
    assert _c([a], []) == ["InBody 13 nov 2026: borró"]
    viejas = [{**a, "fecha": f"2026-10-{i:02d}"} for i in range(1, 8)]
    nuevas = [{**x, "peso_kg": 1 + x["peso_kg"]} for x in viejas[:3]] + [{**a, "fecha": f"2026-09-{i:02d}"} for i in range(1, 8)]
    assert _c(viejas, [*nuevas, *viejas[3:]]) == ["Importó 10 mediciones InBody (3 reemplazadas)"]


def _node(js):
    fuente = "".join((SITE / f).read_text(encoding="utf-8") for f in ("base.js", "iconos.js", "componentes.js", "componentes_nav.js", "componentes_datos.js", "componentes_grupo.js", "componentes_chat.js"))
    return fuente + js


@pytest.mark.skipif(not shutil.which("node"), reason="sin node")
def test_la_hoja_pinta_zonas_y_renglon_y_sin_rango_no_truena():
    from test_sitio_arte import DOM
    js = DOM + _node("""
const fila = (x) => ({ nombre: "n", unidad: "kg", zona: "", textoZona: "", aria: "a", normal: [0, 0], barra: 50, valor: "1", ticks: [[0, "0"]], ...x });
const g = DS.ibGrupo({ franja: [{ texto: "Bajo", pct: 30 }, { texto: "Normal", pct: 40, normal: true }],
  filas: [fila({ normal: [30, 40], colores: ["aviso", "bien", "mal"], zonaColor: "bien", zona: "normal", normalTxt: "Normal: 59.9 – 81.1 kg" }), fila({})] });
const cl = (n) => ((n.attrs || {}).class || "").split(" ");
const con = (n, c) => todos(n).filter((x) => cl(x).includes(c));
console.log(JSON.stringify({
  filas: con(g, "ib-fila").map((f) => ({ orden: f.hijos.map((x) => cl(x)[0]),
    tira: con(con(f, "ib-tira")[0], "ib-z").map((x) => [cl(x)[1], x.attrs.style]),
    pista: todos(con(f, "ib-pista")[0]).flatMap(cl).filter((c) => /^(ib-z|z-|c-)/.test(c)),
    normal: con(con(f, "ib-pista")[0], "ib-normal").map((x) => x.attrs.style) })),
  txt: con(g, "ib-normal-txt").map((n) => (n.hijos[0] || {}).texto) }));
""")
    r = subprocess.run(["node"], input=js, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[:600]
    r = json.loads(r.stdout)
    a, b = r["filas"]
    assert a["orden"] == b["orden"] == ["ib-nombre", "ib-tira", "ib-pista", "ib-ticks", "ib-normal-txt"]   # la tira, arriba y siempre con su lugar
    assert a["tira"] == [["z-aviso", "left:0%;width:30%"], ["z-bien", "left:30%;width:40%"], ["z-mal", "left:70%;width:30%"]]
    assert b["tira"] == []                                      # sin zonas: tira vacía
    assert a["pista"] == b["pista"] == []                       # la pista, sin colores de zona
    assert a["normal"] == ["left:30%;width:40%"]                # y con su franja normal neutra de siempre
    assert r["txt"] == ["Normal: 59.9 – 81.1 kg", ""]          # sin rango: renglón vacío pero reservado
