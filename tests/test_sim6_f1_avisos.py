"""Sim6 F1, small items: the chat mute confirmation lives in the composer's one-line slot, and the Hoy group panel clears the bottom bar."""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def test_muting_the_chat_says_so_in_the_existing_status_line_in_both_languages():
    chat = (ROOT / "site" / "vista_chat.js").read_text(encoding="utf-8")
    assert 'S.caja.aviso(T(S.silenciado ? "sitio.chat.silenciado_ok" : "sitio.chat.activado_ok"))' in chat
    comp = (ROOT / "site" / "componentes_chat.js").read_text(encoding="utf-8")
    assert "form.aviso = " in comp and comp.count('class: "cc-error"') == 1   # no second line: the same slot as the errors
    for idioma in ("es", "en"):
        textos = yaml.safe_load((ROOT / "i18n" / f"{idioma}.yaml").read_text(encoding="utf-8"))
        assert textos["sitio.chat.silenciado_ok"] and textos["sitio.chat.activado_ok"]
    es = yaml.safe_load((ROOT / "i18n" / "es.yaml").read_text(encoding="utf-8"))
    assert es["sitio.chat.silenciado_ok"] == "Ya no te llegarán avisos de este chat. Los mensajes siguen aquí."
    assert es["sitio.chat.activado_ok"] == "Avisos activados."


def test_the_group_panel_link_clears_the_bottom_bar_with_a_token_space():
    css = (ROOT / "site" / "styles.css").read_text(encoding="utf-8")
    regla = next(linea for linea in css.splitlines() if linea.startswith(".sn-integrantes {"))
    assert "margin-bottom: var(--space-16)" in regla
