"""Motion tokens exist, every tappable element has a pressed state, and transitions use tokens instead of raw times."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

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


# ---------- P2: nothing appears out of nowhere ----------

def _added_css():
    return (SITE / "componentes.css").read_text()


def _block(css, start):
    """The text of the `{ ... }` block that opens right after `start` (nested braces balanced)."""
    i = css.index(start)
    j = css.index("{", i)
    depth, k = 0, j
    while True:
        depth += {"{": 1, "}": -1}.get(css[k], 0)
        if depth == 0:
            return css[j:k + 1]
        k += 1


def test_details_animate_height_with_tokens_and_only_without_reduced_motion():
    css = _added_css()
    block = _block(css, "@supports (interpolate-size: allow-keywords)")
    assert "@media (prefers-reduced-motion: no-preference)" in block
    assert "::details-content" in block and "block-size" in block and "content-visibility" in block
    assert "transition: block-size var(--dur-normal) var(--ease-suave)" in block
    assert "details[open]:not(.act-mas)::details-content { block-size: auto; }" in block


def test_dialogs_rise_and_fade_in_and_out_without_reduced_motion():
    block = _block(_added_css(), "@media (prefers-reduced-motion: no-preference) {\n  .dialogo")
    assert ".dialogo, .v-esc" in block and "translateY" in block
    assert "overlay var(--dur-normal) allow-discrete" in block and "display var(--dur-normal) allow-discrete" in block
    assert "@starting-style" in block and ".dialogo::backdrop" in block and ".dialogo[open]::backdrop" in block
    assert "html:not(.js) dialog.dialogo-pagina:not([open]) { opacity: 1; transform: none; }" in block   # no-JS pages keep their cards


def test_passing_notices_slide_in_and_out_without_reduced_motion():
    css = _added_css()
    block = _block(css, "@media (prefers-reduced-motion: no-preference) {\n  .toast")
    for selector in (".toast, .aviso-pasajero", ".toast.saliendo, .aviso-pasajero.saliendo", ".banner-cambio"):
        assert selector in block
    assert "var(--dur-normal) var(--ease-suave)" in block and "forwards" in block


def test_bd_panel_collapses_by_grid_rows_with_reduced_motion_off_switch():
    css = _added_css()
    assert re.search(r"\.bd-panel \{[^}]*grid-template-rows: 0fr; transition: grid-template-rows var\(--dur-normal\)", css)
    assert ".bd-panel.bd-abierto { grid-template-rows: 1fr; }" in css
    assert re.search(r"reduce\) \{[^}]*\.bd-panel, \.bd-panel-i \{ transition: none; \}", css)


def test_all_new_motion_rules_use_only_tokens():
    css = _added_css()
    tail = css[css.index("/* Motion (P2): native details"):]
    assert not re.findall(r"(?<![\w.-])\d*\.?\d+(?:ms|s)\b", re.sub(r"/\*.*?\*/", "", tail, flags=re.S))


def _base_node(js):
    es = (SITE / "i18n" / "es.json").read_text(encoding="utf-8")
    pre = """
const timers = [];
globalThis.setTimeout = (f, ms) => { timers.push([ms, f]); };
const mk = (anims) => {
  const el = { removed: false, remove() { this.removed = true; }, setAttribute() {}, removeAttribute() {}, getAnimations: () => anims };
  el.classList = { add: (c) => { el.clases = (el.clases || []).concat(c); } };
  return el;
};
let toasts = [];
globalThis.document = { body: { append: (e) => toasts.push(e) }, getElementById: () => null, documentElement: {},
  createElement: () => mk([]) };
globalThis.navigator = { onLine: true };
"""
    fuente = (SITE / "base.js").read_text(encoding="utf-8")
    out = subprocess.run(["node"], input=fuente + pre + "TEXTOS = " + es + ";\n" + js, capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def test_toast_stays_its_time_then_leaves_softly_or_at_once_under_reduced_motion():
    if not shutil.which("node"):
        pytest.skip("sin node")
    r = _base_node("""
const out = {};
avisarAccion("ok", false); avisarAccion("mal", true);
out.tiempos = timers.map((t) => t[0]);
const [bien, malo] = toasts;
timers[0][1]();   // time up, no animation running (reduced motion): gone at once
out.sinAnimacion = [bien.removed, bien.clases];
let terminar;
const corriendo = { finished: new Promise((ok) => { terminar = ok; }) };
const suave = mk([corriendo]);
retirarSuave(suave);
out.antes = suave.removed;
terminar();
Promise.resolve().then(() => Promise.resolve()).then(() => Promise.resolve()).then(() => {
  out.despues = suave.removed;
  out.clase = suave.clases;
  console.log(JSON.stringify(out));
});
""")
    assert r["tiempos"] == [2500, 6000]
    assert r["sinAnimacion"] == [True, ["saliendo"]]
    assert r["antes"] is False and r["despues"] is True and r["clase"] == ["saliendo"]
