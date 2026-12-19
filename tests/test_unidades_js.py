"""Guard for the km/miles helper in the site: only `site/base.js` (the `U` object) may write a distance unit or divide by 1.609.
Every other `site/*.js` asks `U.label()`, `U.paceLabel()`, `U.dist()`, `U.pace()`. A deliberate exception carries `// unidades: ok`.
Texts that live in the i18n catalog (`{n} km`) are checked by the U4 guard, not here."""
import re
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"
SKIP = {"base.js", "catalogo.js", "iconos.js"}   # the helper itself, the design catalog (sample data) and a generated file
# a unit written as text: «} km», «x /km», «"km/h"», a unit: "km" tile, «1.609»
PATTERNS = [re.compile(p) for p in (r"\}\s?km\b", r"[ `]/km\b", r"km/h", r"unidad:\s*[\"']km[\"']", r"1\.609")]


def test_no_unit_text_outside_the_helper():
    found = []
    for f in sorted(SITE.glob("*.js")):
        if f.name in SKIP:
            continue
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if line.lstrip().startswith(("//", "*", "/*")) or "unidades: ok" in line:
                continue
            if any(p.search(line) for p in PATTERNS):
                found.append(f"{f.name}:{n}: {line.strip()[:120]}")
    assert not found, "distance units written outside site/base.js (use U.*, or mark `// unidades: ok`):\n" + "\n".join(found)


def test_helper_is_there():
    base = (SITE / "base.js").read_text(encoding="utf-8")
    assert "const U = (() =>" in base and "1.609344" in base
