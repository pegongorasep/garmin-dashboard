#!/bin/sh
# Local test rig: temporary web (SQLite, :8000) + fake data + Android emulator with the debug app + WebView CDP.
# Never uses production: run_web.sh is always called with --temporal. Only ever touches emulator-5554.
# Usage: scripts/emulador.sh        (idempotent; each step is skipped if already running)
#        then: node --experimental-websocket scripts/cdp.js '<js expression>'
# Login in the app: type admin@prueba.test, the 6-digit code is printed in /tmp/ahi_web.log.
set -e
cd "$(dirname "$0")/.."
SDK="$HOME/Library/Android/sdk"
ADB="$SDK/platform-tools/adb -s emulator-5554"
LOG=/tmp/ahi_web.log

# 1. Local web (background), migrated SQLite
if ! curl -s -o /dev/null http://127.0.0.1:8000/salud; then
  nohup ./run_web.sh --temporal > "$LOG" 2>&1 &
  until curl -s -o /dev/null http://127.0.0.1:8000/salud; do sleep 1; done
fi

# 2. Fake data (admin + group + chat photos + runs)
.venv/bin/python scripts/seed_local.py

# 3. Emulator
if ! "$SDK/platform-tools/adb" devices | grep -q emulator-5554; then
  nohup "$SDK/emulator/emulator" -avd Pixel_9_API_35 -no-snapshot-save > /tmp/ahi_emulator.log 2>&1 &
fi
"$SDK/platform-tools/adb" wait-for-device
until [ "$($ADB shell getprop sys.boot_completed | tr -d '\r')" = "1" ]; do sleep 2; done

# 4. Debug build pointing at the host (10.0.2.2); cleartext only in src/debug
(cd apps/android && JAVA_HOME="/Applications/Android Studio.app/Contents/jbr/Contents/Home" \
  ./gradlew assembleDebug -PbaseUrl=http://10.0.2.2:8000 -q)
APK=$(ls apps/android/app/build/outputs/apk/debug/*.apk | head -1)
$ADB install -r "$APK"
echo "Ready. Web log (login codes): $LOG"
