"""Sim baja3: fixes found by looking at Baja California on the simulated phone."""
import re
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"


def test_pet_chooser_loop_survives_drawing_the_figure():
    """`figura()` runs right after the chooser is built; if it cancelled `eligeLoop` the two pets stayed unposed for ever
    (found on the phone: head on the ground, body floating above it). Only a full `detener()` may cancel the chooser."""
    code = (SITE / "vista_monito.js").read_text()
    assert re.search(r"function detener\(conservaElige\)", code)
    assert "if (!conservaElige) cancelAnimationFrame(eligeLoop);" in code
    for name in ("figura(entra)", "baila()", "bailar(nivel)"):
        body = code.split(f"function {name}", 1)[1].split("detener(", 1)[1]
        assert body.startswith("true)"), f"{name} must call detener(true)"
