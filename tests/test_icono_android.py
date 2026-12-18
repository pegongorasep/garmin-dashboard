from scripts import iconos_pwa


def test_android_icons_match_generator():
    for rel, text in iconos_pwa.android_files().items():
        assert (iconos_pwa.ANDROID_RES / rel).read_text() == text, f"{rel} is stale: run scripts/iconos_pwa.py --variant app"


def _png_info(data):
    import struct
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    w, h, depth, color = struct.unpack(">IIBB", data[16:26])
    return w, h, depth, color


def test_play_graphics_sizes_and_opacity():
    import struct
    import zlib
    files = iconos_pwa.play_files()
    assert _png_info(files["icon-512.png"]) == (512, 512, 8, 6)           # 32-bit
    assert _png_info(files["feature-1024x500.png"]) == (1024, 500, 8, 2)  # 24-bit, no alpha
    # every icon pixel (including the corners) is fully opaque
    data = files["icon-512.png"]
    pos, idat = 8, b""
    while pos < len(data):
        n, = struct.unpack(">I", data[pos:pos + 4])
        if data[pos + 4:pos + 8] == b"IDAT":
            idat += data[pos + 8:pos + 8 + n]
        pos += 12 + n
    raw = zlib.decompress(idat)
    stride = 1 + 512 * 4
    assert all(raw[r * stride + 1 + 3::4][:512] == b"\xff" * 512 for r in range(512))


def test_play_graphics_are_current():
    for name, data in iconos_pwa.play_files().items():
        assert (iconos_pwa.PLAY_DIR / name).read_bytes() == data, f"{name} is stale: run scripts/iconos_pwa.py --variant play"
