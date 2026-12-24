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


# ---------- the loose mark (inside the app) and the tile (icons only) ----------

TILE_SHA256 = {   # the tile outputs as they were before the loose mark existed: icons must not change
    "logo.svg": "2240d94f9d7b53ab0acbf568f089f513564b83befd42c2aa48002b2236211300",
    "logo-carga.svg": "d3194d52f9d5b5032f8d452a52eb319562ead14b1f785565ef8d1bc1264001b6",
    "favicon.svg": "27fcffd94404511721f6d6f62cfecf0c34c39856677caa0e3b8a62a3cd443055",
    "icono-192.png": "969f4d0308547c9e60f5c37b91d97f4efb74d4e1a6d685962d56bf76f8fa77ae",
    "icono-512.png": "31f49d8176030b274062b7e0cc0263c8dc7496275a228a16c2c9e199ee9261b9",
    "icono-maskable-512.png": "f3824bfae9ea668200b33cfd16ed982096365c83a540b358741808973985e2d9",
    "apple-touch-icon.png": "e73dcd095a12d29bcb752087ad64ae7c4d0f3dde9f0ce9ec9ede73b0188d1d0d",
    "icono-aviso.png": "3858a2bff112219b6a3560465b0ab22d513a2cf4dd5a7b094e11d02e6a227483",
    "favicon-32.png": "cd8d3c10cb0988800ab68aeef35ceee1f787e33c81e62cff17962831f9fb64b5",
}


def test_tile_outputs_are_byte_identical_to_before(files):
    import hashlib
    for name, digest in TILE_SHA256.items():
        assert hashlib.sha256(files[name]).hexdigest() == digest, f"{name} changed: the tile is for icons only and must not change"


def test_loose_mark_has_no_tile_and_reads_on_both_pages(files):
    for name in ("logo-suelto.svg", "logo-carga-suelto.svg"):
        text = files[name].decode()
        assert "<svg" in text and "<rect" not in text and "tile" not in text and "var(" not in text   # no navy square, no page dependence
        assert iconos_pwa.hexa(iconos_pwa.HEAD) in text and iconos_pwa.hexa(iconos_pwa.BODY) in text   # turquoise head, mango top
        assert text.count(iconos_pwa.hexa(iconos_pwa.BG)) >= 4   # the navy outline around the white wave, arm and body
    loading = files["logo-carga-suelto.svg"].decode()
    assert "prefers-reduced-motion" in loading and "ahi-wave" in loading and "ahi-band" in loading and "ahi-head" in loading
    assert "<style>" not in files["logo-suelto.svg"].decode()


def test_the_app_uses_the_loose_mark_and_icons_keep_the_tile():
    site = iconos_pwa.SITE
    components = (site / "componentes.js").read_text(encoding="utf-8")
    assert '"/logo-carga-suelto.svg" : "/logo-suelto.svg"' in components and "/logo.svg" not in components
    assert 'src="/logo-carga-suelto.svg"' in (site / "index.html").read_text(encoding="utf-8")
    landing = (iconos_pwa.ROOT / "web" / "plantillas" / "landing.html").read_text(encoding="utf-8")
    assert landing.count('src="/logo-suelto.svg"') == 2 and 'src="/logo.svg"' not in landing
    css = (iconos_pwa.ROOT / "web" / "estaticos" / "landing.css").read_text(encoding="utf-8")
    assert not any("border-radius" in line for line in css.splitlines() if ".ld-logo" in line or ".ld-marca img" in line)
    assert '"/logo-suelto.svg"' in (site / "sw.js").read_text(encoding="utf-8")
    base = (iconos_pwa.ROOT / "web" / "plantillas" / "base.html").read_text(encoding="utf-8")
    assert "/favicon.svg" in base   # the tab icon is still the tile


def test_loose_mark_is_not_clipped_by_its_viewbox_even_when_the_hand_waves():
    import math
    x0, y0, w, h = iconos_pwa.LOOSE_VIEW
    pivot = (38 - x0, 48 - y0)   # the animation's transform-origin, measured from the viewBox corner
    assert 'transform-origin:%gpx %gpx' % pivot in iconos_pwa.loose_markup(animated=True)
    wave = [la for la in iconos_pwa.loose_scene() if la["part"] == "wave"][0]
    reach = wave["w"] / 2
    tip = (16 - 38, 44 - 48)   # the hand's tip relative to the real pivot
    for deg in range(-24, 15):
        a = math.radians(deg)
        x = 38 + tip[0] * math.cos(a) - tip[1] * math.sin(a)
        y = 48 + tip[0] * math.sin(a) + tip[1] * math.cos(a)
        assert x - reach >= x0 + 4 and y - reach >= y0 + 4, deg
    assert 52 - 34 >= y0 and 119 + 3 <= y0 + h and 110 <= x0 + w - 4   # head top, body base, arm
