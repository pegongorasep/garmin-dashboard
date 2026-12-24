"""Simulation 2: with miles selected the numbers were converted but the label still said «km». Every `Tm("<key>")` call of the site needs the
`<key>_mi` text in both languages, and the `_mi` texts must not say «km»."""
import re
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parent.parent


def test_every_distance_text_read_with_tm_has_its_miles_text_in_both_languages():
    usados = set()
    for js in (RAIZ / "site").glob("*.js"):
        usados |= set(re.findall(r'\bTm\("([a-z_.0-9]+)"', js.read_text(encoding="utf-8")))
    assert usados
    for idioma in ("es", "en"):
        textos = yaml.safe_load((RAIZ / "i18n" / f"{idioma}.yaml").read_text(encoding="utf-8"))
        for clave in usados:
            assert f"{clave}_mi" in textos, (idioma, clave)
            assert not re.search(r"\bkm\b", re.sub(r"\{[^}]*\}", "", textos[f"{clave}_mi"]), re.I), (idioma, clave)
