"""Accessibility (older eyes): the text colors that changed pass 4.5:1 against what they sit on, in both themes (computed from diseno/tokens.json)."""
import json
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
TOKENS = {x["name"]: x["value"] for x in json.loads((RAIZ / "diseno" / "tokens.json").read_text(encoding="utf-8"))["color"]["tokens"]}


def _color(nombre, tema):
    v = TOKENS[nombre]
    return v[tema] if isinstance(v, dict) else v


def _lum(hexa):
    r, g, b = (int(hexa.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4   # noqa: E731
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contraste(a, b):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def test_text_colors_pass_4_5_on_their_backgrounds_in_both_themes():
    pares = [("accent", "page"), ("accent", "surface"), ("muted", "page"), ("muted", "surface"), ("bad-texto", "page"), ("bad-texto", "surface"),
             ("ink-2", "page"), ("ink", "page")]
    for tema in ("oscuro", "claro"):
        for texto, fondo in pares:
            assert contraste(_color(texto, tema), _color(fondo, tema)) >= 4.5, (tema, texto, fondo)
        for z in range(1, 6):   # the zone bar labels
            assert contraste(_color(f"on-z{z}", tema), _color(f"z{z}", tema)) >= 4.5, (tema, f"z{z}")
    assert contraste(_color("on-ok", "claro"), _color("ok", "claro")) >= 4.5   # text on the green fill


def test_errors_use_the_text_red_and_small_controls_grow_their_touch_area():
    css = (RAIZ / "site" / "componentes.css").read_text(encoding="utf-8")
    assert "color: var(--bad-texto)" in re.search(r"\.coments-error \{[^}]*\}", css).group(0)
    assert "color: var(--bad-texto)" in re.search(r"\.cc-error \{[^}]*\}", css).group(0)
    assert "font: 400 var(--text-l)" in re.search(r"\.campo input, [^{]*\{[^}]*\}", css).group(0)   # iOS zooms into smaller fields
    assert "font: 400 var(--text-l)" in re.search(r"\.cc-campo \{[^}]*\}", css).group(0)
    assert "::after" in css and "Hit areas" in css


def test_no_text_under_12_px_in_the_style_sheets():
    for archivo in ("componentes.css", "styles.css", "viaje.css"):
        css = (RAIZ / "site" / archivo).read_text(encoding="utf-8")
        for m in re.finditer(r"font(?:-size)?:\s*(?:(?:italic|normal|bold|\d{3})\s+)*(\d+(?:\.\d+)?)px", css):
            assert float(m.group(1)) >= 12, (archivo, m.group(0))
