"""Drive the debug app on emulator-5554 and save Play Store phone screenshots.

Usage: capture.py <server_log> <output_dir>
Needs the screenshot server on 127.0.0.1:8001 and the debug APK built with -PbaseUrl=http://10.0.2.2:8001.
Only ever talks to emulator-5554. Navigation goes through the WebView DevTools socket (scripts/cdp.js).
"""

import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SDK = Path.home() / "Library/Android/sdk"
ADB = [str(SDK / "platform-tools/adb"), "-s", "emulator-5554"]
PACKAGE = "com.ahilallevas.app"
EMAIL = "alex@example.invalid"
# Play locale -> key used in screens.json anchors (the iOS series uses es-MX).
LOCALES = {"es-419": "es-MX", "en-US": "en-US"}
# The Pixel 9 is 1080x2424 (2.24:1); Play wants at most 2:1.
SIZE = "1080x2160"


def adb(*args: str, binary: bool = False):
    out = subprocess.run([*ADB, *args], check=True, capture_output=True).stdout
    return out if binary else out.decode()


def shell(*args: str) -> str:
    return adb("shell", *args)


def cdp(expression: str):
    run = subprocess.run(
        ["node", "--experimental-websocket", str(ROOT / "scripts/cdp.js"), expression],
        capture_output=True, text=True, cwd=ROOT, timeout=30,
    )
    if run.returncode:
        raise RuntimeError(run.stderr.strip()[-300:])
    return json.loads(run.stdout) if run.stdout.strip() else None


def ui_nodes():
    shell("uiautomator", "dump", "/sdcard/ui.xml")
    xml = adb("exec-out", "cat", "/sdcard/ui.xml")
    nodes = []
    for node in re.finditer(r"<node[^>]*>", xml):
        attrs = dict(re.findall(r'([\w-]+)="([^"]*)"', node.group(0)))
        nums = list(map(int, re.findall(r"\d+", attrs.get("bounds", ""))))
        if len(nums) == 4:
            attrs["center"] = ((nums[0] + nums[2]) // 2, (nums[1] + nums[3]) // 2)
            nodes.append(attrs)
    return nodes


def wait_node(match, timeout=30):
    deadline = time.time() + timeout
    while time.time() < deadline:
        for node in ui_nodes():
            if match(node):
                return node
        time.sleep(1)
    raise RuntimeError("Expected UI element did not appear")


def tap(node):
    shell("input", "tap", str(node["center"][0]), str(node["center"][1]))


def codes_in(log: Path) -> list:
    # Same pattern as the iOS UI test: the server logs "...: 123456".
    return re.findall(r": (\d{6})\b", log.read_text(errors="ignore"))


def new_code(log: Path, seen: int) -> str:
    for _ in range(30):
        codes = codes_in(log)
        if len(codes) > seen:
            return codes[-1]
        time.sleep(1)
    raise RuntimeError("The local server did not log a sign-in code")


def sign_in(log: Path):
    tap(wait_node(lambda n: n.get("text") in ("Continue with email", "Continuar con correo")
                  or "email" in n.get("text", "").lower() or "correo" in n.get("text", "").lower()))
    field = wait_node(lambda n: n.get("class", "").endswith("EditText"))
    tap(field)
    shell("input", "text", EMAIL)
    shell("input", "keyevent", "KEYCODE_BACK")  # hide the keyboard
    buttons = [n for n in ui_nodes() if n.get("class", "").endswith("Button")]
    seen = len(codes_in(log))
    tap(buttons[0])  # "Send me the code": the primary Compose button comes first
    time.sleep(3)
    field = wait_node(lambda n: n.get("class", "").endswith("EditText"))
    tap(field)
    shell("input", "text", new_code(log, seen))
    shell("input", "keyevent", "KEYCODE_BACK")
    buttons = [n for n in ui_nodes() if n.get("class", "").endswith("Button")]
    tap(buttons[0])  # "Enter"
    # First login asks about notifications: decline (the secondary button).
    tap(wait_node(lambda n: n.get("text") in ("Not now", "Ahora no")))
    # Then, once ever, the app asks «¿Tienes un reloj inteligente?» (only where Health Connect exists): answer «No tengo».
    try:
        tap(wait_node(lambda n: n.get("text") in ("No tengo", "I don't have one"), timeout=12))
    except RuntimeError:
        pass
    wait_web()
    time.sleep(5)  # let the WebView persist its session cookie


def demo_mode(on: bool):
    if on:
        shell("settings", "put", "global", "sysui_demo_allowed", "1")
        for cmd in (
            "enter", "clock -e hhmm 0941", "battery -e level 100 -e plugged false",
            "network -e wifi show -e level 4 -e fully true", "network -e mobile hide",
            "notifications -e visible false",
        ):
            shell("am", "broadcast", "-a", "com.android.systemui.demo", "-e", "command", *cmd.split(" ", 1)[0:1],
                  *(cmd.split(" ")[1:]))
    else:
        shell("am", "broadcast", "-a", "com.android.systemui.demo", "-e", "command", "exit")
        shell("settings", "put", "global", "sysui_demo_allowed", "0")


def launch():
    shell("am", "force-stop", PACKAGE)
    shell("am", "start", "-n", f"{PACKAGE}/.MainActivity")


def wait_web(timeout=60):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if cdp("document.readyState === 'complete' && !!document.body && document.body.innerText.length > 20") is True:
                return
        except Exception:
            pass
        time.sleep(1)
    raise RuntimeError("The web view did not load (is the sign-in done?)")


def wait_anchor(anchor: str, timeout=40):
    deadline = time.time() + timeout
    a = json.dumps(anchor)
    # The anchor is visible text or an accessibility label (the iOS tests match both).
    expr = (f"!!document.body && (document.body.innerText.includes({a}) || "
            f"[...document.querySelectorAll('[aria-label],[title],[alt]')].some(e => "
            f"['aria-label','title','alt'].some(k => (e.getAttribute(k) || '').includes({a}))))")
    while time.time() < deadline:
        try:
            if cdp(expr) is True:
                return
        except Exception:
            pass
        time.sleep(1)
    raise RuntimeError(f"Anchor not found: {anchor!r}")


def main():
    log, out = Path(sys.argv[1]), Path(sys.argv[2])
    screens = json.loads((ROOT / "apps/screenshots/ios/screens.json").read_text())
    shell("wm", "size", SIZE)
    # The store screenshots show the light «Arena» theme: force light for the run and restore the emulator's mode after.
    night = shell("cmd", "uimode", "night").strip().rsplit(" ", 1)[-1]
    shell("cmd", "uimode", "night", "no")
    try:
        demo_mode(True)
        shell("pm", "clear", PACKAGE)  # start signed out so the run is repeatable
        launch()
        time.sleep(4)
        sign_in(log)
        for locale, key in LOCALES.items():
            shell("cmd", "locale", "set-app-locales", PACKAGE, "--locales", locale)
            launch()  # a fresh process picks the new locale up
            time.sleep(4)
            wait_web()
            (out / locale).mkdir(parents=True, exist_ok=True)
            for screen in screens:
                deadline = time.time() + 40
                while True:
                    try:
                        cdp(f"location.hash = {json.dumps(screen['path'].split('#', 1)[1])}; true")
                        wait_anchor(screen["anchors"][key], 8)
                        break
                    except Exception:
                        if time.time() > deadline:
                            raise
                time.sleep(2)
                cdp("document.querySelectorAll('dialog[open]').forEach(d => d.close()); true")  # arrival scenes
                time.sleep(1.5)  # animations settle
                (out / locale / f"{screen['name']}.png").write_bytes(adb("exec-out", "screencap", "-p", binary=True))
                print(f"{locale}/{screen['name']}")
    finally:
        demo_mode(False)
        shell("cmd", "uimode", "night", night if night in ("yes", "no", "auto") else "auto")
        shell("wm", "size", "reset")
        shell("cmd", "locale", "set-app-locales", PACKAGE, "--locales", "en-US")


if __name__ == "__main__":
    main()
