"""Sim6 B7 E1: «Tu más larga» (`hoy.mas_larga`) is also painted on the Viajes home, where people without a plan (the walkers) live."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

SITE = Path(__file__).resolve().parent.parent / "site"


def _helper() -> str:
    src = (SITE / "vista_viajes.js").read_text(encoding="utf-8")
    assert "const masLargaViajes" in src, "the Viajes home has no «Tu más larga» line"
    return src[src.index("const masLargaViajes"):src.index("/** What goes under the headline of Viajes")]


@pytest.mark.skipif(not shutil.which("node"), reason="sin node")
def test_the_viajes_home_paints_the_longest_line_only_when_python_says_so():
    js = f"""
const h = (tag, attrs, ...kids) => ({{ tag, cls: attrs.class, kids }});
const textoMasLarga = (m) => m.tipo + ":" + m.km;
{_helper()}
console.log(JSON.stringify([masLargaViajes({{ hoy: {{ mas_larga: [{{ tipo: "caminata", km: 3 }}] }} }}), masLargaViajes({{ hoy: {{}} }}), masLargaViajes({{}})]));
"""
    r = json.loads(subprocess.run(["node"], input=js, capture_output=True, text=True, check=True).stdout)
    assert r[0] == [{"tag": "p", "cls": "hoy-estado ancha", "kids": ["caminata:3"]}] and r[1] == [] and r[2] == []


def test_the_longest_line_sits_in_the_viajes_header_list():
    src = (SITE / "vista_viajes.js").read_text(encoding="utf-8")
    assert "...masLargaViajes(d)" in src
