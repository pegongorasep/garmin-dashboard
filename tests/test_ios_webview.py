"""Guard: every WKWebView the iOS app creates must be pinned (Auto Layout constraints or a fixed frame).

A web view left to its intrinsic size has a 0-height viewport: CSS `vh`/`%` heights collapse (it cut the chat and hid
the outing monito on Android). See docs/CONTRATO_APP.md section 5 and tests/test_android_webview.py."""
import re
from pathlib import Path

APP = Path(__file__).resolve().parent.parent / "apps" / "ios" / "AhiLaLlevas"


def _pinned(text: str, var: str) -> bool:
    v = re.escape(var)
    constrained = all(re.search(rf"\b{v}\.{edge}Anchor\.constraint\(", text) for edge in ("top", "leading", "trailing", "bottom"))
    return (
        re.search(rf"\b{v}\.translatesAutoresizingMaskIntoConstraints\s*=\s*false", text) is not None and constrained
    ) or re.search(rf"\b{v}\.autoresizingMask\s*=", text) is not None


def test_every_wkwebview_is_pinned():
    found = 0
    for f in APP.rglob("*.swift"):
        text = f.read_text(encoding="utf-8")
        for m in re.finditer(r"\blet\s+(\w+)\s*=\s*WKWebView\(frame:\s*([^,]+),", text):
            found += 1
            var, frame = m.group(1), m.group(2).strip()
            fixed_frame = frame != ".zero" and "CGRect(" in frame and ".zero" not in frame
            assert fixed_frame or _pinned(text, var), f"{f.name}: WKWebView `{var}` is not pinned by constraints or a fixed frame"
        # Any other way of creating one (no frame label) would dodge the check above.
        assert len(re.findall(r"\bWKWebView\(", text)) == len(re.findall(r"\blet\s+\w+\s*=\s*WKWebView\(frame:", text)), (
            f"{f.name}: create WKWebView with `let x = WKWebView(frame: ..., configuration: ...)` so the guard can see it")
    assert found >= 1   # the main web container (the outing monito joins in phase I10)
