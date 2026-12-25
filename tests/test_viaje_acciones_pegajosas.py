"""Sim6 B7: on the route picker (a group with no route) the sticky action block must leave the route cards reachable.
The block used to carry the version note too (139 px of an 844 px phone: 115 px of the first card row were covered on the first screen)."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from test_sitio_arte import con_node
from test_sitio_viaje import _pantalla

SITE = Path(__file__).resolve().parent.parent / "site"
CHROME = shutil.which("google-chrome") or shutil.which("chromium") or "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


@con_node
def test_the_version_note_is_outside_the_sticky_action_block():
    r = _pantalla("""
d.rutas.forEach((x) => { x.base = x.id; x.version = "correr"; x.versiones = {
  correr: { km: x.km, linea: "l", etiqueta: "", resumen: "0", pct: 0 }, caminar: { km: x.km / 4, linea: "l", etiqueta: "", resumen: "0", pct: 0 } }; });
d.puede_version = true; d.version = "correr";
VIAJE.pintar(raiz, d, { csrf: "c" });
const nota = todos(raiz).find((p) => (p.attrs || {}).class === "v-version-nota");
const acciones = todos(raiz).find((p) => (p.attrs || {}).class === "v-acciones");
console.log(JSON.stringify({ nota: !!nota, dentro: !!acciones && todos(acciones).includes(nota) }));
""", estado="sin_empezar", ruta=None)
    assert r["nota"] and not r["dentro"], r


@pytest.mark.skipif(not Path(CHROME).exists() and not shutil.which(CHROME), reason="sin Chrome")
def test_the_sticky_block_covers_less_than_two_thirds_of_the_first_route_card_row(tmp_path):
    pagina = tmp_path / "acciones.html"
    css = "".join(f'<link rel="stylesheet" href="file://{SITE}/{f}">' for f in ("tokens.css", "styles.css", "componentes.css", "viaje.css"))
    cartas = "".join('<button class="v-ruta" style="height:146px">r</button>' for _ in range(6))
    pagina.write_text(f"""<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">{css}
<body><main><section class="v-card">
<div style="height:406px">map and header</div>
<div class="v-fila-rutas">{cartas}</div>
<div class="v-cuerpo" style="height:374px">stops</div>
<p class="v-version-nota">note</p>
<div class="v-acciones"><div class="segmento" style="height:44px">a</div><button class="boton" id="v-accion">Seguir esta ruta</button></div>
</section></main><pre id="salida"></pre>
<script>
setTimeout(() => {{
  const carta = document.querySelector(".v-ruta").getBoundingClientRect();
  const acc = document.querySelector(".v-card > .v-acciones").getBoundingClientRect();
  document.getElementById("salida").textContent = JSON.stringify({{ tapado: Math.max(0, carta.bottom - acc.top) / carta.height, alto: acc.height }});
}}, 300);
</script>""")
    r = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-sandbox", "--allow-file-access-from-files",
                        "--virtual-time-budget=3000", "--window-size=390,844", "--dump-dom", f"file://{pagina}"],
                       capture_output=True, text=True, timeout=60)
    out = json.loads(r.stdout.split('<pre id="salida">')[1].split("</pre>")[0].replace("&quot;", '"'))
    assert out["tapado"] < 0.67, out
