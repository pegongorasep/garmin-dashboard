"""Plan: an unfinished easy session inside the return-from-injury week is not shown as a red «Incompleta !» reprimand."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

SITE = Path(__file__).resolve().parent.parent / "site"


@pytest.mark.skipif(shutil.which("node") is None, reason="node missing")
def test_incomplete_chip_is_neutral_during_the_return_week():
    fuente = (SITE / "app.js").read_text(encoding="utf-8")
    funcion = re.search(r"function estadoSesion\(est\) \{.*?\n\}\n", fuente, re.S).group(0)
    js = ("const T = (k) => k.replace('sitio.ses.', '');\nlet regreso = null;\nconst ui = () => ({ regreso });\n" + funcion
          + "\nconst a = estadoSesion({ estado: 'incompleta' });\nregreso = 'Vuelves de una lesión';\n"
          "const b = estadoSesion({ estado: 'incompleta' });\nconst c = estadoSesion({ estado: 'no_hecha' });\n"
          "console.log(JSON.stringify([a, b, c]));")
    a, b, c = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
    assert a["texto"] == "incompleta" and a["simbolo"] == "!"          # outside the window: as before
    assert b["texto"] == "vuelta_suave" and b["simbolo"] != "!"        # inside it: neutral wording, no «!»
    assert c["texto"] != "vuelta_suave"                                 # a missed session is untouched
