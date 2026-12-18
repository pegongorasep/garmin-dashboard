"""Native app outing screen: site/monito_salida.html + .js draw the monito with `AhiMonito.poner` for every pose and side, no errors (node)."""
import json
import os
import re
import subprocess
from pathlib import Path

from test_sitio_arte import SITE, con_node

JS = Path(__file__).resolve().parent / "monito_salida.js"


def _correr(reducido="0"):
    r = subprocess.run(["node", str(JS), str(SITE)], capture_output=True, text=True, env={**os.environ, "REDUCIDO": reducido})
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


@con_node
def test_poner_dibuja_cada_pose_y_lado_sin_errores():
    r = _correr()
    assert r["hechos"] == 24 and r["pintado"] is True and r["cuadros"] <= 1   # one animation loop, never a pile of them


@con_node
def test_con_movimiento_reducido_no_anima():
    assert _correr("1")["cuadros"] == 0


def test_la_pagina_carga_solo_lo_minimo_sin_scripts_en_linea():
    html = (SITE / "monito_salida.html").read_text(encoding="utf-8")
    assert re.findall(r'<script src="([^"]+)"', html) == ["monito_datos.js", "vestuario.js", "corredor.js", "monito_salida.js"]
    assert not re.search(r"<script(?![^>]*\bsrc=)", html)
    assert 'href="tokens.css"' in html
