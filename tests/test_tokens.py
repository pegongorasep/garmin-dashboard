"""site/tokens.css sale de diseno/tokens.json y todo el CSS/JS usa solo variables que existen."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from scripts import tokens

USAN = [*ROOT.glob("site/*.css"), *ROOT.glob("site/*.js"), *ROOT.glob("web/estaticos/*.css"),
        *ROOT.glob("web/plantillas/*.html")]


def test_tokens_css_al_dia():
    assert tokens.main(["--check"]) == 0, "corre: python scripts/tokens.py"


def test_referencias_resueltas_y_tema_por_tema():
    css = (ROOT / "site/tokens.css").read_text()
    assert "{" not in "".join(re.findall(r"--[\w-]+: ([^;]*);", css))   # sin "{accent}" literal
    assert len(re.findall(r"^\s*color-scheme: dark;", css, re.M)) == 1 and len(re.findall(r"^\s*color-scheme: light;", css, re.M)) == 2
    t = json.loads((ROOT / "diseno/tokens.json").read_text())
    assert tokens.variables(t, "oscuro")["focus"] == tokens.variables(t, "oscuro")["accent"]


def test_toda_variable_usada_existe():
    css = (ROOT / "site/tokens.css").read_text()
    definidas = set(re.findall(r"--([\w-]+):", css))
    faltan = {}
    for f in USAN:
        texto = f.read_text()
        locales = set(re.findall(r"--([\w-]+)\s*:", texto)) | set(re.findall(r'setProperty\("--([\w-]+)"', texto))
        for v in re.findall(r"var\(--([\w-]+)", texto):
            if v not in definidas and v not in locales and not re.fullmatch(r"g|z|sello-", v):   # var(--g${n}) en app.js; var(--z${n}), var(--sello-${name}) in viaje_pasaporte.js
                faltan.setdefault(f.name, set()).add(v)
    assert not faltan, faltan


def test_pie_idioma_es_selector():
    from web.sitio import pie_sitio
    h = pie_sitio("en", "tok", "/x")
    assert '<select id="pie-idioma-sel" name="idioma">' in h and '<option value="en" lang="en" selected>' in h
    assert "<noscript>" in h and 'name="siguiente" value="/x"' in h and "aria-current" not in h


def _luminance(hex_color: str) -> float:
    channels = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _contrast(a: str, b: str) -> float:
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_tema_claro_arena_y_festejo():
    t = json.loads((ROOT / "diseno/tokens.json").read_text())
    light, dark = tokens.variables(t, "claro"), tokens.variables(t, "oscuro")
    assert (light["page"], light["surface"], light["ink"]) == ("#f5f0e6", "#fffdf9", "#23262b")
    assert dark["page"] == "#111a24" and dark["surface"] == "#1a2532"          # the dark theme does not change
    assert _contrast(light["muted"], light["page"]) >= 4.5 and _contrast(light["muted"], light["surface"]) >= 4.5
    assert light["ring"] == "rgba(60, 45, 20, 0.10)"
    assert (light["festejo"], dark["festejo"]) == ("#f7b538", "#f7b538")
    assert (light["on-festejo"], dark["on-festejo"]) == ("#23262b", "#111a24")
    assert (light["festejo-bg"], dark["festejo-bg"]) == ("#fdf0cf", "#3a2f14")
    for theme in (light, dark):
        assert _contrast(theme["on-festejo"], theme["festejo"]) >= 4.5


def test_tema_js_sigue_al_sistema_sin_nada_guardado():
    import json as _json
    import subprocess
    assert (ROOT / "site/tema.js").read_text() == (ROOT / "web/estaticos/tema.js").read_text()
    script = r"""
const fs = require("fs");
function run(saved, search, systemLight) {
  const attrs = {}; const meta = { v: "dark light", setAttribute(k, v) { this.v = v; }, };
  global.location = { search };
  global.localStorage = { getItem: () => saved };
  global.window = { matchMedia: () => ({ matches: systemLight }) };
  global.document = { documentElement: { setAttribute(k, v) { attrs[k] = v; } },
    querySelector: () => meta, querySelectorAll: () => [], addEventListener() {} };
  new Function(fs.readFileSync(process.argv[1], "utf8"))();
  return attrs["data-theme"];
}
console.log(JSON.stringify([run(null, "", true), run(null, "", false), run("dark", "", true), run("light", "", false),
  run("dark", "?tema=claro", false), run(null, "?tema=oscuro", true)]));
"""
    out = subprocess.run(["node", "-e", script, str(ROOT / "site/tema.js")], capture_output=True, text=True, check=True).stdout
    assert _json.loads(out) == ["light", "dark", "dark", "light", "light", "dark"]
