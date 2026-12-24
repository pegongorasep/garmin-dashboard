import json
import struct
from pathlib import Path

import pytest

from scripts import iconos_pwa


@pytest.fixture(scope="module")
def files():
    return iconos_pwa.ios_files()   # drawing 1024 px is slow: once per module


def _ihdr(data):
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">IIBB", data[16:26])   # width, height, depth, color type


def test_ios_icon_is_1024_opaque(files):
    icon = files["AppIcon.png"]
    assert _ihdr(icon) == (1024, 1024, 8, 2)     # color type 2 = RGB, no alpha channel (App Store rejects alpha)


def test_ios_contents_json_points_to_the_png(files):
    contents = json.loads(files["Contents.json"])
    image, = contents["images"]
    assert image["filename"] == "AppIcon.png" and image["size"] == "1024x1024" and image["platform"] == "ios"


def test_ios_icon_is_current(files):
    for name, data in files.items():
        expected = data if isinstance(data, bytes) else data.encode()
        assert (iconos_pwa.IOS_ICONSET / name).read_bytes() == expected, f"{name} is stale: run scripts/iconos_pwa.py --variant ios"
        assert Path(iconos_pwa.IOS_ICONSET / name).exists()


def test_launch_files_are_current_and_follow_the_system_appearance():
    launch = iconos_pwa.ios_launch_files()
    for name, data in launch.items():
        expected = data if isinstance(data, bytes) else data.encode()
        assert (iconos_pwa.IOS_ASSETS / name).read_bytes() == expected, f"{name} is stale: run scripts/iconos_pwa.py --variant ios"
    colors = json.loads(launch["LaunchBackground.colorset/Contents.json"])["colors"]
    plain, = [c for c in colors if "appearances" not in c]
    dark, = [c for c in colors if "appearances" in c]
    assert plain["color"]["components"]["red"] == "0.961"      # Arena page #f5f0e6 in light
    assert dark["color"]["components"]["red"] == "0.067"       # #111a24 in dark
    assert _ihdr(launch["BrandMark.imageset/BrandMark.png"])[:2] == (288, 288)
