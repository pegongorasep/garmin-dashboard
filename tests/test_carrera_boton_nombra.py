"""Sim6 B6: «Marcar como carrera» names the run it applies to (date + km) and asks once before marking; unmarking needs no question."""
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parent.parent
SEMANAS = (RAIZ / "site" / "vista_semanas.js").read_text(encoding="utf-8")
ACTIVIDADES = (RAIZ / "site" / "vista_actividades.js").read_text(encoding="utf-8")


def _menu() -> str:
    return SEMANAS.split("function menuCarrera(", 1)[1].split("\n}\n", 1)[0]


def test_the_button_and_the_more_options_summary_carry_the_date_and_km_in_their_accessible_name():
    menu = _menu()
    assert 'sitio.act.marcar_carrera_de' in menu and 'sitio.act.mas_de' in menu and '"aria-label"' in menu


def test_marking_asks_first_and_unmarking_does_not():
    menu = _menu()
    assert "grupoDialogo(" in menu and "sitio.act.carrera_confirma" in menu
    assert "a.carrera ? mandar() : preguntar()" in menu.replace("\n", " ")


def test_both_callers_pass_the_date_of_the_run():
    assert "detalleActividad(a.detalle, a, fecha)" in SEMANAS and "filaActividad(acts[0], x.fecha)" in SEMANAS
    assert "detalleActividad(a.detalle, a, a.fecha)" in ACTIVIDADES


def test_the_new_texts_exist_in_both_languages_with_the_same_placeholders():
    for lang in ("es", "en"):
        cat = yaml.safe_load((RAIZ / "i18n" / f"{lang}.yaml").read_text(encoding="utf-8"))
        assert "{fecha}" in cat["sitio.act.carrera_confirma"] and "{km}" in cat["sitio.act.carrera_confirma"]
        assert "{fecha}" in cat["sitio.act.marcar_carrera_de"] and "{fecha}" in cat["sitio.act.mas_de"]
