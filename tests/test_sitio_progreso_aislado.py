"""Progreso: la composición sin rango normal de % de grasa se pinta, y una tarjeta que truena no tumba las demás (node)."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from dashboard.metricas import inbody as ib
from test_sitio_arte import DOM

SITE = Path(__file__).resolve().parent.parent / "site"
con_node = pytest.mark.skipif(not shutil.which("node"), reason="sin node")
INBODY = Path(__file__).resolve().parent / "fixtures" / "inbody_pedro.json"


def _node(js):
    r = subprocess.run(["node"], input=js, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def _sin_rango_pgc():
    """La composición como la de producción: mediciones sin `rangos["pgc"]` (la barra de % de grasa sale sin franja ni zona)."""
    d = json.loads(INBODY.read_text(encoding="utf-8"))
    meds = [ib.convertir(x) for x in d["mediciones"]]
    for m in meds:
        for k in ("pgc", "pgc:normal"):
            (m.get("rangos") or {}).pop(k, None)
    return ib.composicion({**d, "mediciones": meds})


@con_node
def test_cuerpo_pinta_sin_rango_normal_de_pgc():
    c = _sin_rango_pgc()
    pgc = next(f for f in c["hoja"]["obesidad"] if f["id"] == "pgc")
    assert "normal" not in pgc and "zona" not in pgc   # lo que manda Python sin el rango
    src = (SITE / "vista_progreso.js").read_text(encoding="utf-8")
    trozo = src[src.index("// --- Composición corporal"):src.index("// --- Cuerpo: recuperación")]
    base = "".join((SITE / f).read_text(encoding="utf-8") for f in ("base.js", "iconos.js", "componentes.js", "componentes_nav.js", "componentes_datos.js", "componentes_grupo.js", "componentes_chat.js"))
    js = DOM + base + """
const PINTAR = { cuerpo: [] }; const miniLinea = () => ({});
MESES.push(..."ene feb mar abr may jun jul ago sep oct nov dic".split(" "));
""" + trozo + """
const t = tarjetaComposicion(%s); console.log(JSON.stringify({ ok: !!t }));
""" % json.dumps(c)
    assert _node(js) == {"ok": True}


@con_node
def test_una_tarjeta_que_truena_no_tumba_las_demas():
    src = (SITE / "vista_progreso.js").read_text(encoding="utf-8")
    fuente = src[src.index("function tarjetaSegura("):src.index("function renderProgreso(")]
    js = """
const T = (k) => k; const h = (t, a, ...x) => ({ t, a, x }); const errores = []; console.error = (...a) => errores.push(a[0]);
%s
const r = [tarjetaSegura(() => "bien"), tarjetaSegura(() => { throw new Error("x"); }), tarjetaSegura(() => null)];
console.log(JSON.stringify({ r, errores }));
""" % fuente
    r = _node(js)
    assert r["r"][0] == "bien" and r["r"][2] is None
    assert r["r"][1]["x"][0]["x"] == ["sitio.err.tarjeta"] and len(r["errores"]) == 1
