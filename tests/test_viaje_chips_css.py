"""Simulation 2: with four controls in the top row of the trip map, the pills stretched into tall blobs and «Ver zona» wrapped in two lines.
The row must keep one line and one height per pill, and only the route pill may shrink."""
import re
from pathlib import Path

CSS = (Path(__file__).resolve().parent.parent / "site" / "viaje.css").read_text(encoding="utf-8")


def regla(selector: str) -> str:
    cuerpos = re.findall(r"^" + re.escape(selector) + r"\s*\{([^}]*)\}", CSS, re.M)   # every rule of that selector, joined
    assert cuerpos, selector
    return " ".join(cuerpos)


def test_chips_row_does_not_stretch_its_items():
    assert "align-items: flex-start" in regla(".v-chips")


def test_every_chip_is_one_line_of_fixed_height_and_does_not_shrink():
    r = regla(".v-chips > *")
    assert "height: 44px" in r and "white-space: nowrap" in r and "flex: none" in r


def test_only_the_route_pill_shrinks():
    assert "flex: 0 1 auto" in regla(".v-chips > .v-etq")
