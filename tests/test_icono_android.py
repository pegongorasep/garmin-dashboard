from scripts import iconos_pwa


def test_android_icons_match_generator():
    for rel, text in iconos_pwa.android_files().items():
        assert (iconos_pwa.ANDROID_RES / rel).read_text() == text, f"{rel} is stale: run scripts/iconos_pwa.py --variant app"
