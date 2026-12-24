#!/bin/sh
# Store screenshots straight from the simulator (no XCUITest): launch the installed Debug app on each screen of screens.json and
# take `simctl io screenshot`. Used when the accessibility tree of the web view is not exposed (iOS 18.1 simulator) so the
# fastlane anchors cannot be matched. Needs the app installed and signed in against the disposable server on :8001
# (run PolishChecks/testSetupSignIn once), a booted simulator and AHI_UDID. Output: <out>/<locale>/iPhone 16 Pro Max-<name>.png
# Usage: AHI_UDID=<udid> capture_simctl.sh <out dir>
set -e
OUT="$1"; UDID="$AHI_UDID"; APP=com.ahilallevas.app
HERE="$(cd "$(dirname "$0")" && pwd)"
xcrun simctl ui "$UDID" appearance light
xcrun simctl status_bar "$UDID" override --time 9:41 --dataNetwork wifi --wifiMode active --wifiBars 3 \
  --cellularMode active --cellularBars 4 --batteryState charged --batteryLevel 100
for pair in es-MX:es_MX en-US:en_US; do
  loc="${pair%%:*}"; lc="${pair##*:}"; mkdir -p "$OUT/$loc"
  python3 - "$HERE/screens.json" <<'PY' | while IFS='	' read -r name path; do
import json, sys
for s in json.load(open(sys.argv[1])):
    print(s["name"] + "\t" + s["path"])
PY
    xcrun simctl terminate "$UDID" "$APP" 2>/dev/null || true
    xcrun simctl launch "$UDID" "$APP" -AHI_BASE_URL http://localhost:8001 -AHI_START_PATH "$path" \
      -AppleLanguages "($loc)" -AppleLocale "$lc" > /dev/null
    sleep "${AHI_WAIT:-14}"
    xcrun simctl io "$UDID" screenshot "$OUT/$loc/iPhone 16 Pro Max-$name.png" 2>/dev/null
    echo "$loc/$name"
  done
done
xcrun simctl status_bar "$UDID" clear
