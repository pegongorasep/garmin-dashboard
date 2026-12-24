"""The two fixed bottom bars (group strip over the tab bar) live in one fixed container; the page keeps its end clear of both (Chrome headless).
Day 9: «Abrir chat» / «Cambiar de viaje» stayed under the bars until the person scrolled."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

SITE = Path(__file__).resolve().parent.parent / "site"
CHROME = shutil.which("google-chrome") or shutil.which("chromium") or "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def _medir_barra_inferior() -> str:
    """The real `medirBarraInferior` of vista_viajes.js (and the observer line), cut out of the source."""
    src = (SITE / "vista_viajes.js").read_text()
    i = src.index("function medirBarraInferior()")
    j = src.index("medirBarraInferior();\n", src.index("new ResizeObserver(medirBarraInferior)")) + len("medirBarraInferior();\n")
    return src[i:j]


def test_la_pagina_reserva_el_alto_de_las_dos_barras_fijas():
    html = (SITE / "index.html").read_text()
    assert re.search(r'<div id="barras-fijas">\s*<div id="tabs"></div>\s*<div id="selector-grupos"></div>\s*</div>', html)
    css = (SITE / "componentes.css").read_text() + (SITE / "styles.css").read_text()
    assert not re.search(r"(^|\n)\.tabs\s*\{[^}]*position:\s*fixed", css)   # only the container is fixed
    assert not re.search(r"#selector-grupos\s*\{[^}]*position:\s*fixed", css)


@pytest.mark.skipif(not Path(CHROME).exists() and not shutil.which(CHROME), reason="sin Chrome")
def test_ningun_boton_queda_bajo_las_barras_fijas_al_final_de_la_pagina(tmp_path):
    pagina = tmp_path / "barras.html"
    pagina.write_text(f"""<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="stylesheet" href="file://{SITE}/tokens.css"><link rel="stylesheet" href="file://{SITE}/styles.css">
<link rel="stylesheet" href="file://{SITE}/componentes.css"><link rel="stylesheet" href="file://{SITE}/viaje.css">
<body><main>
  <section id="vista-hoy">{"<p>Un renglón de la página de Hoy.</p>" * 40}
    <button class="boton" id="abrir-chat">Abrir chat</button>
    <a class="boton sec" id="cambiar" href="#x">Cambiar el viaje del grupo</a>
  </section>
  <section class="v-card" id="selector-de-rutas">{"<p>Rutas</p>" * 5}
    <div class="v-acciones"><button class="boton" id="v-accion">Empezar este viaje</button></div>
  </section>
</main>
<div id="barras-fijas">
  <div id="tabs"><nav class="tabs"><a href="#a">Viajes</a><a href="#b">Entreno</a></nav></div>
  <div id="selector-grupos"><div class="selector-grupos"><div class="sg-tarjeta">Los Ancona<br>Campeche<br>IA</div></div></div>
</div>
<pre id="salida"></pre>
<script>
const $ = (id) => document.getElementById(id);
{_medir_barra_inferior()}
const botones = () => [...document.querySelectorAll("button.boton, a.boton")].filter((b) => b.id !== "v-accion");
function tapados() {{
  window.scrollTo(0, 1e6);
  const arriba = $("barras-fijas").getBoundingClientRect().top;
  return botones().filter((b) => b.getBoundingClientRect().bottom > arriba + 0.5).map((b) => b.id);
}}
setTimeout(() => {{
  const salida = {{}};
  salida.alto = $("barras-fijas").getBoundingClientRect().height;
  salida.medido = parseFloat(document.body.style.getPropertyValue("--barra-inferior"));
  salida.tapados = tapados();
  // the strip grows by itself (faces, fonts); the container's ResizeObserver then calls this same function (headless virtual time draws no frames)
  $("selector-grupos").firstChild.style.height = "180px";
  medirBarraInferior();
  setTimeout(() => setTimeout(() => setTimeout(() => {{
    salida.alto2 = $("barras-fijas").getBoundingClientRect().height;
    salida.medido2 = parseFloat(document.body.style.getPropertyValue("--barra-inferior"));
    salida.tapados2 = tapados();
    const acc = document.querySelector(".v-acciones").getBoundingClientRect();
    salida.acciones_sobre_barras = acc.bottom <= $("barras-fijas").getBoundingClientRect().top + 0.5;
    $("salida").textContent = JSON.stringify(salida);
  }}, 400), 400), 400);
}}, 300);
</script>""")
    r = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-sandbox", "--allow-file-access-from-files",
                        "--virtual-time-budget=3000", "--window-size=390,844", "--dump-dom", f"file://{pagina}"],
                       capture_output=True, text=True, timeout=60)
    out = json.loads(r.stdout.split('<pre id="salida">')[1].split("</pre>")[0].replace("&quot;", '"'))
    assert out["alto"] >= 100 and abs(out["medido"] - out["alto"]) <= 1, out   # both bars measured as one
    assert out["tapados"] == [] and out["tapados2"] == [], out
    assert out["alto2"] > out["alto"] and abs(out["medido2"] - out["alto2"]) <= 1, out   # measuring again follows the growth
    assert out["acciones_sobre_barras"], out


@pytest.mark.skipif(not Path(CHROME).exists() and not shutil.which(CHROME), reason="sin Chrome")
def test_el_dialogo_de_confirmacion_se_ve_centrado_y_sobre_las_barras(tmp_path):
    """«Ya estoy bien» asks first in a modal dialog: it must be centred in the viewport and nothing (the fixed bars) may sit over its buttons."""
    pagina = tmp_path / "dialogo.html"
    pagina.write_text(f"""<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="stylesheet" href="file://{SITE}/tokens.css"><link rel="stylesheet" href="file://{SITE}/styles.css">
<link rel="stylesheet" href="file://{SITE}/componentes.css"><link rel="stylesheet" href="file://{SITE}/viaje.css">
<body><main>{"<p>Hoy</p>" * 60}</main>
<div id="barras-fijas"><div id="tabs"><nav class="tabs"><a href="#a">Viajes</a><a href="#b">Entreno</a></nav></div>
<div id="selector-grupos"><div class="selector-grupos"><div class="sg-tarjeta">Los Ancona</div></div></div></div>
<dialog class="dialogo" id="d"><div class="dl-cab"><h3 class="dl-t">Plan en pausa desde el lunes 4</h3></div>
<div class="dl-cuerpo"><p>Texto largo de confirmación. {"Texto. " * 30}</p><div class="botones"><button class="boton" id="si">Ya estoy bien</button>
<button class="boton sec" id="no">Cancelar</button></div></div></dialog><pre id="salida"></pre>
<script>
window.scrollTo(0, 400);
const d = document.getElementById("d");
d.style.transition = "none";   // the rise animation (24px) draws no frames in headless virtual time: measure the resting place
d.style.transform = "none";
d.showModal();
setTimeout(() => {{
  const r = d.getBoundingClientRect();
  const enMedio = (el) => {{ const b = el.getBoundingClientRect(); return document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2); }};
  const salida = {{ arriba: r.top, abajo: innerHeight - r.bottom, izq: r.left, der: innerWidth - r.right,
    si_libre: d.contains(enMedio(document.getElementById("si"))), no_libre: d.contains(enMedio(document.getElementById("no"))) }};
  document.getElementById("salida").textContent = JSON.stringify(salida);
}}, 200);
</script>""")
    r = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-sandbox", "--allow-file-access-from-files",
                        "--virtual-time-budget=2000", "--window-size=390,844", "--dump-dom", f"file://{pagina}"],
                       capture_output=True, text=True, timeout=60)
    out = json.loads(r.stdout.split('<pre id="salida">')[1].split("</pre>")[0].replace("&quot;", '"'))
    assert out["si_libre"] and out["no_libre"], out
    assert abs(out["arriba"] - out["abajo"]) <= 2 and abs(out["izq"] - out["der"]) <= 2, out
