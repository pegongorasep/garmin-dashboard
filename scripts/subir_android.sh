#!/bin/sh
# Ship the Android app to Play internal testing: scripts/subir_android.sh [--actualizacion opcional|obligatoria] ["what changed"]
# Other lanes: scripts/subir_android.sh --lane aab|apk [version_code:N] | interna draft:true
set -e
cd "$(dirname "$0")/../apps/android"
export BUNDLE_GEMFILE="$PWD/../Gemfile" FASTLANE_SKIP_UPDATE_CHECK=1 FASTLANE_HIDE_CHANGELOG=1
act=""
if [ "$1" = "--actualizacion" ]; then act="actualizacion:$2"; shift 2; fi
if [ "$1" = "--lane" ]; then shift; lane="$1"; shift; exec bundle exec fastlane "$lane" "$@"; fi
if [ -n "$1" ]; then exec bundle exec fastlane interna notas:"$1" $act; fi
exec bundle exec fastlane interna $act
