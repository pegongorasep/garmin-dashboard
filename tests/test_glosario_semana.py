"""Sim6 B6: the Semana card ends with ONE collapsed «¿Qué significa?» legend (Z2, calidad, descarga, lpm, carga), es + en."""
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parent.parent
SEMANAS = (RAIZ / "site" / "vista_semanas.js").read_text(encoding="utf-8")
TERMINOS = ("z2", "calidad", "descarga", "lpm", "carga")


def test_the_week_card_ends_with_a_collapsed_legend():
    tarjeta = SEMANAS.split("function tarjetaEstaSemana(", 1)[1].split("\n}\n", 1)[0]
    assert "glosarioSemana()" in tarjeta and tarjeta.index("calendarioSemana(d, s)") < tarjeta.index("glosarioSemana()")
    glosario = SEMANAS.split("function glosarioSemana(", 1)[1].split("\n}\n", 1)[0]
    assert "DS.desplegable(" in glosario and "abierto" not in glosario and "sitio.glos.titulo" in glosario
    assert "sitio.glos.${t}" in glosario and all(f'"{t}"' in glosario for t in TERMINOS)


def test_the_five_entries_exist_in_both_languages():
    for lang, titulo in (("es", "¿Qué significa?"), ("en", "What does it mean?")):
        cat = yaml.safe_load((RAIZ / "i18n" / f"{lang}.yaml").read_text(encoding="utf-8"))
        assert cat["sitio.glos.titulo"] == titulo
        for t in TERMINOS:
            assert len(cat[f"sitio.glos.{t}"]) > 20
