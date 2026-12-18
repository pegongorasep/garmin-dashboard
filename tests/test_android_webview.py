"""Guard: every WebView the Android app creates must get MATCH_PARENT layout params.

With WRAP_CONTENT (Compose AndroidView's default) the page's viewport height is 0: CSS `vh`/`%` heights collapse
(it cut the chat and hid the outing monito). See docs/CONTRATO_APP.md section 5."""
import re
from pathlib import Path

APP = Path(__file__).resolve().parent.parent / "apps" / "android" / "app" / "src" / "main" / "java"
FULL = "ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT)"


def test_every_webview_is_match_parent():
    found = 0
    for f in APP.rglob("*.kt"):
        text = f.read_text(encoding="utf-8")
        n = len(re.findall(r"\bWebView\(\s*ctx", text))
        if n:
            found += n
            assert text.count(FULL) >= n, f"{f.name}: a WebView without MATCH_PARENT layout params"
    assert found >= 2   # MainActivity and the outing monito
