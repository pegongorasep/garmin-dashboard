"""S2b: el ruteo del modo sencillo (rutaSencillo de site/vista_sencillo.js, en node) y el archivo nuevo del sitio."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

SITE = Path(__file__).resolve().parent.parent / "site"


def _rutas(entradas):
    src = (SITE / "vista_sencillo.js").read_text(encoding="utf-8")
    i = src.index("function rutaSencillo(")
    fn = src[i:src.index("\n}\n", i) + 3]
    js = fn + f"\nconsole.log(JSON.stringify({json.dumps(entradas)}.map(rutaSencillo)));"
    return json.loads(subprocess.run(["node"], input=js, capture_output=True, text=True, check=True).stdout)


@pytest.mark.skipif(not shutil.which("node"), reason="sin node")
def test_rutas_del_modo_sencillo():
    entradas = ["", "hoy", "plan", "progreso", "progreso/cuerpo", "juntos", "grupo", "viaje", "viaje/mio", "progreso/viaje",
                "juntos/3", "juntos/3/viaje", "juntos/persona/7", "grupo/3", "ayuda", "algo-raro"]
    assert _rutas(entradas) == ["viaje", "viaje", "viaje", "viaje", "viaje", "viaje", "viaje", "viaje", "viaje/mio", "viaje/mio",
                                "juntos/3", "juntos/3/viaje", "juntos/persona/7", "juntos/3", "ayuda", "viaje"]


def test_archivo_nuevo_servido_y_en_el_index(web_ctx):
    from web import sitio
    assert sitio.ESTATICOS_SITE["vista_sencillo.js"] == "text/javascript"
    html = (SITE / "index.html").read_text(encoding="utf-8")
    assert html.index("vista_sencillo.js") < html.index('src="vistas.js"') and 'id="vista-viaje"' in html
    assert web_ctx.cliente().get("/vista_sencillo.js").status_code == 200


def test_textos_del_modo_sencillo_en_los_dos_idiomas():
    import yaml
    es, en = (yaml.safe_load((SITE.parent / "i18n" / f"{x}.yaml").read_text(encoding="utf-8")) for x in ("es", "en"))
    claves = {k for k in es if k.startswith("sitio.sencillo.")}
    assert claves and claves == {k for k in en if k.startswith("sitio.sencillo.")}
    codigo = (SITE / "vista_sencillo.js").read_text(encoding="utf-8")
    import re
    assert set(re.findall(r'T\("(sitio\.sencillo\.[\w]+)"', codigo)) <= claves


@pytest.mark.skipif(not shutil.which("node"), reason="sin node")
def test_chat_chiquito_conserva_lo_escrito_y_el_foco_al_repintar():
    src = (SITE / "vista_sencillo.js").read_text(encoding="utf-8")
    i = src.index("const borradoresChico")
    fn = src[i:src.index("\n}\n", src.index("function sencilloChatChico(")) + 3]
    js = """
const T = (k) => k, grupoCache = { lista: [] }, chatPonerGlobitos = () => {}, chatPost = async () => ({ texto: "x" });
const chatChicoNuevos = () => "", chatTextoError = () => "", sencilloMensajeChico = (m) => m, pastillasActualizar = () => {};
const nuevaCaja = () => { const c = new EventTarget(); c.value = ""; return c; };
const DS = { chatChico: (o) => { const campo = nuevaCaja(), n = { dataset: {}, isConnected: true, poner() {}, caja: { querySelector: () => campo, foco: () => { n.foco = true; } } };
  n.opts = o; n.campo = campo; return n; } };
""" + fn + """
const a = sencilloChatChico(3);
a.campo.value = "hola que"; a.campo.dispatchEvent(new Event("input")); a.campo.dispatchEvent(new Event("focusin"));
a.isConnected = false;   // el repintado quita el nodo viejo
const b = sencilloChatChico(3), otro = sencilloChatChico(4);
setTimeout(() => {
  const antes = [b.campo.value, b.foco === true, otro.campo.value, !otro.foco];
  b.opts.caja.onEnviar("hola").then(() => { const c = sencilloChatChico(3); console.log(JSON.stringify([...antes, c.campo.value])); });
}, 5);
"""
    assert json.loads(subprocess.run(["node"], input=js, capture_output=True, text=True, check=True).stdout) == ["hola que", True, "", True, ""]
