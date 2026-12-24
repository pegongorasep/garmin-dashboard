import struct
import subprocess
import sys

import pytest

from scripts import iconos_pwa


@pytest.fixture(scope="module")
def files():
    return iconos_pwa.web_files()   # drawing the PNGs is slow: once per module


def _ihdr(data):
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">IIBB", data[16:26])


def test_web_files_are_current(files):
    for name, data in files.items():
        assert (iconos_pwa.SITE / name).read_bytes() == data, f"{name} is stale: run scripts/iconos_pwa.py --variant web"


def test_web_png_sizes(files):
    assert _ihdr(files["icono-192.png"])[:2] == (192, 192)
    assert _ihdr(files["icono-512.png"])[:2] == (512, 512)
    assert _ihdr(files["icono-maskable-512.png"]) == (512, 512, 8, 2)   # full bleed, opaque
    assert _ihdr(files["apple-touch-icon.png"]) == (180, 180, 8, 2)
    assert _ihdr(files["favicon-32.png"])[:2] == (32, 32)
    assert _ihdr(files["icono-aviso.png"]) == (96, 96, 8, 6)


def test_the_four_variants_are_the_ones_the_script_offers():
    assert iconos_pwa.VARIANTS == ("web", "app", "play", "ios")
    bad = subprocess.run([sys.executable, str(iconos_pwa.ROOT / "scripts" / "iconos_pwa.py"), "--variant", "nope"],
                         capture_output=True, text=True)
    assert bad.returncode != 0 and "web, app, play, ios" in bad.stderr


def test_face_follows_the_in_app_figure_and_simplifies_when_small():
    full = {(round(l["c"][0]), round(l["c"][1]), l["r"]) for l in iconos_pwa.scene("full") if l["part"] == "face" and l["kind"] == "disc"}
    assert full == {(57, 58, 3.15), (75, 58, 3.15)}   # +-0.3 r, 0.2 r below the centre, radius 0.105 r (r = 30, centre 66, 52)
    small = [l["r"] for l in iconos_pwa.scene("small") if l["part"] == "face" and l["kind"] == "disc"]
    assert all(r > 3.15 for r in small)


def test_logo_svgs_have_no_bars_and_the_loading_one_respects_reduced_motion(files):
    for name in ("logo.svg", "logo-carga.svg", "favicon.svg"):
        text = files[name].decode()
        assert "<svg" in text and "<rect" in text and "var(--z" not in text
    assert "<style>" not in files["logo.svg"].decode()
    loading = files["logo-carga.svg"].decode()
    assert "prefers-reduced-motion" in loading and "ahi-wave" in loading and "ahi-band" in loading
