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
    return json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)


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
