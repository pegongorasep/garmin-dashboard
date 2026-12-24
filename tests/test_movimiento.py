"""Motion tokens exist, every tappable element has a pressed state, and transitions use tokens instead of raw times."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
MOTION_TOKENS = {
    "dur-rapido": "120ms",
    "dur-normal": "220ms",
    "dur-festejo": "500ms",
    "ease-suave": "cubic-bezier(0.22, 1, 0.36, 1)",
    "ease-rebote": "cubic-bezier(0.34, 1.56, 0.64, 1)",
}
PRESSED = [".boton", ".boton-ico", ".tabs a", ".segmento button", ".desplegable summary", ".fila-ses > summary", "a.card[href]",
           ".chc-btn", ".chc-resumen", ".card-mas", ".sg-tarjeta", ".sn-pastilla"]
# Selectors whose transitions keep their own raw times: celebrations, map scenes and trip race, loaders / skeletons.
EXEMPT_PREFIXES = (".cel-", ".vr-", ".mv-", ".v-", ".esq", ".avatar.av-cargando", ".cargando", ".en-espera")


def _rules(css):
    """(selector, body) pairs; at-rule wrappers are flattened (good enough for a lock)."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    return [(m.group(1).strip(), m.group(2)) for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css)]


def test_motion_tokens_exist():
    tokens = {x["name"]: x["value"] for x in json.loads((ROOT / "diseno/tokens.json").read_text())["motion"]["tokens"]}
    css = (SITE / "tokens.css").read_text()
    for name, value in MOTION_TOKENS.items():
        assert tokens[name] == value
        assert f"--{name}: {value};" in css


def test_every_tappable_element_has_a_pressed_state():
    css = (SITE / "styles.css").read_text()
    pressed = " ".join(sel for sel, _ in _rules(css) if sel.endswith(":active"))
    missing = [name for name in PRESSED if name not in pressed]
    assert not missing, missing
    body = " ".join(body for sel, body in _rules(css) if sel.endswith(":active") and "transform" in body)
    assert "scale(" in body and "filter" in body
    assert "@media (prefers-reduced-motion: reduce)" in css and "transform: none" in css


def test_transitions_use_tokens_not_raw_times():
    raw = re.compile(r"(?<![\w.-])\d*\.?\d+(?:ms|s)\b")
    problems = []
    for name in ("componentes.css", "styles.css"):
        for selector, body in _rules((SITE / name).read_text()):
            if selector.startswith("@") or selector.lstrip().startswith(EXEMPT_PREFIXES):
                continue
            for declaration in re.findall(r"transition(?:-duration)?\s*:\s*([^;]+)", body):
                times = [t for t in raw.findall(declaration) if t not in ("0s", "0ms")]
                if times:
                    problems.append(f"{name}: {selector[:50]} -> {declaration}")
    assert not problems, "\n".join(problems)


def test_reduced_motion_covers_the_pulses():
    styles = (SITE / "styles.css").read_text()
    assert re.search(r"reduce\) \{[^@]*\.gm-mas\.gm-pulso, \.gm-baila svg > g \{ animation: none; \}", styles)
    assert re.search(r"reduce\) \{ \.v-yo-mas\.v-pulso circle \{ animation: none; \}", (SITE / "viaje.css").read_text())
