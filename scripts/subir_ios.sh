#!/bin/sh
# Ship the iOS app to TestFlight: scripts/subir_ios.sh ["what changed"]
# Other lanes: scripts/subir_ios.sh --lane check|build
set -e
cd "$(dirname "$0")/../apps/ios"
export BUNDLE_GEMFILE="$PWD/../Gemfile" FASTLANE_SKIP_UPDATE_CHECK=1 FASTLANE_HIDE_CHANGELOG=1
if [ "$1" = "--lane" ]; then shift; lane="$1"; shift; exec bundle exec fastlane "$lane" "$@"; fi
if [ -n "$1" ]; then exec bundle exec fastlane beta notas:"$1"; fi
exec bundle exec fastlane beta
