#!/bin/sh
# Ship the Android app to Play internal testing: scripts/subir_android.sh ["what changed"]
# Other lanes: scripts/subir_android.sh --lane aab|apk [version_code:N] | interna draft:true
set -e
cd "$(dirname "$0")/../apps/android"
export BUNDLE_GEMFILE="$PWD/../Gemfile" FASTLANE_SKIP_UPDATE_CHECK=1 FASTLANE_HIDE_CHANGELOG=1
if [ "$1" = "--lane" ]; then shift; lane="$1"; shift; exec bundle exec fastlane "$lane" "$@"; fi
if [ -n "$1" ]; then exec bundle exec fastlane interna notas:"$1"; fi
exec bundle exec fastlane interna
