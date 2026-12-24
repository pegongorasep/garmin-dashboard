"""Entreno week header: a comparison line never says «sin corridas» about another week next to a list of runs (persona report: the list
showed 4 runs while the header said «Semana pasada sin corridas»)."""
import json
import subprocess
from pathlib import Path

from test_sitio_arte import con_node

SITE = Path(__file__).resolve().parent.parent / "site"


def _comparacion(semana: dict):
    src = (SITE / "vista_semanas.js").read_text(encoding="utf-8")
    i = src.index("function comparacion(s)")
    j = src.index("const flecha =", i)
    js = ("const T = (k, v) => k + JSON.stringify(v || {}); const Tm = T; const fmt = (x) => String(x); const U = { dist: (x) => x };\n"
          + src[i:j] + "const flecha = () => '';\n" + f"console.log(JSON.stringify(comparacion({json.dumps(semana)})));")
    r = subprocess.run(["node"], input=js, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-800:]
    return json.loads(r.stdout)


@con_node
def test_no_comparison_line_when_the_previous_week_had_no_runs():
    esta = {"estado": "actual", "stats": {"minutos": 120, "km": 12}, "anterior": {"minutos": 0, "km": 0}}
    assert _comparacion(esta) is None
    assert _comparacion({**esta, "estado": "pasada"}) is None


@con_node
def test_comparison_line_still_shows_when_the_previous_week_had_runs():
    esta = {"estado": "actual", "stats": {"minutos": 10, "km": 1}, "anterior": {"minutos": 90, "km": 9}}
    assert "sitio.cmp.total" in _comparacion(esta)


from test_sitio_actividades import HELPERS, site   # noqa: E402,F401  (fixture and node helpers)


def _pasada(sin_fc):
    return {"inicio": "2026-11-16", "fin": "2026-11-22", "n": 2, "sesiones_hechas": 0, "sesiones_total": 3, "pct": 0, "aviso_carga": None,
            "stats": {"corridas": 0, "minutos": 20, "km": 2, "cuenta": "1 caminata", "pct_trote": None},
            "intensidad": {"minutos": {}, "bajo": 0.0, "limbo": 0.0, "alto": 0.0, **({"sin_fc": True} if sin_fc else {})},
            "sugerencia": {"tipo": "sigue", "texto": "Sigue el plan", "titulo": "Sigue el plan"}}


@con_node
def test_last_week_card_shows_no_zone_percentage_without_heart_rate(site):  # noqa: F811
    run, data = site
    textos = {}
    for sin_fc in (True, False):
        data["hoy"]["semana_pasada"] = _pasada(sin_fc)
        textos[sin_fc] = run("return document.querySelector('.sp-resumen') ? document.querySelector('.sp-resumen').textContent : null;")
    assert textos[False] and "zonas bajas" in textos[False]
    assert textos[True] and "zonas bajas" not in textos[True]
