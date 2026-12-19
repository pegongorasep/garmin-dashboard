"""The site forwards the account's language to the native app (AhiApp.idioma) and is a no-op without the bridge."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

SITE = Path(__file__).resolve().parent.parent / "site"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="sin node")

SCRIPT = """
const vm = require("vm"), fs = require("fs");
const code = fs.readFileSync(process.argv[1], "utf8");
function run(win) {
  const ctx = vm.createContext({ window: win, document: {}, localStorage: {}, navigator: { language: "en" }, console });
  vm.runInContext(code + "\\n;avisarIdiomaApp('es');", ctx);
}
const llamadas = [];
run({ AhiApp: { idioma: (c) => llamadas.push(c) } });
run({});                                   // plain Chrome/PWA: no bridge
run({ AhiApp: {} });                       // older app without idioma
run({ AhiApp: { idioma: () => { throw new Error("x"); } } });   // a failing bridge never breaks the site
console.log(JSON.stringify(llamadas));
"""


def test_avisar_idioma_app_llama_si_existe_y_no_falla_si_no():
    r = subprocess.run(["node", "-e", SCRIPT, str(SITE / "base.js")], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == ["es"]


def test_vistas_reenvia_el_idioma_de_data_json():
    assert "avisarIdiomaApp(idioma)" in (SITE / "vistas.js").read_text()


SCRIPT_TEMA = SCRIPT.replace("avisarIdiomaApp('es')", "avisarTemaApp('light')").replace("{ idioma: (c)", "{ tema: (c)").replace("AhiApp: { idioma: () =>", "AhiApp: { tema: () =>").replace("without idioma", "without tema")


def test_avisar_tema_app_llama_si_existe_y_no_falla_si_no():
    r = subprocess.run(["node", "-e", SCRIPT_TEMA, str(SITE / "base.js")], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == ["light"]


def test_vistas_reenvia_el_tema_al_cargar_y_al_cambiar():
    src = (SITE / "vistas.js").read_text()
    assert "avisarTemaApp(temaActual())" in src and "avisarTemaApp(nuevo)" in src
