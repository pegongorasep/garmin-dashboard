"""Sim6 B3: `frases()` (site/base.js) never writes «..» or «!.» when joining the sentences of a card label."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

SITE = Path(__file__).resolve().parent.parent / "site"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="no node")


def _frases(partes):
    base = (SITE / "base.js").read_text(encoding="utf-8")
    fuente = re.search(r"const frases = .*?\.join\(\" \"\);", base, re.S).group(0)
    salida = subprocess.run(["node", "-e", fuente + f"; console.log(JSON.stringify(frases({json.dumps(partes)})))"],
                            capture_output=True, text=True, check=True).stdout
    return json.loads(salida)


def test_no_double_period_or_bang_period():
    assert _frases(["Ruta", "Si prefieren otra ruta, cualquiera del grupo puede cambiarla esta semana.", "Abrir el viaje"]) == (
        "Ruta. Si prefieren otra ruta, cualquiera del grupo puede cambiarla esta semana. Abrir el viaje")
    assert _frases(["You made it to Chichén Itzá!", "", "Open Your trip"]) == "You made it to Chichén Itzá! Open Your trip"
    for texto in (_frases(["a.", "b.", "c."]), _frases(["¿Listo?", "Sí"])):
        assert ".." not in texto and "!." not in texto and "?." not in texto


def test_the_group_card_label_uses_it():
    assert "frases([grande ? grande.textContent : titulo, falta, ...avisos, km, T(abrir)])" in (SITE / "app.js").read_text(encoding="utf-8")


def test_unchosen_pet_in_a_festejo_row_draws_a_paw_not_the_star():
    assert "_mascota$/.test" in (SITE / "celebraciones.js").read_text(encoding="utf-8")


def test_open_run_menu_button_is_in_flow_not_floating():
    assert ".act-mas[open] > button" in (SITE / "componentes.css").read_text(encoding="utf-8")
