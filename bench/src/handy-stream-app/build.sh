#!/bin/bash
# Builds HandyStream.app (default ~/Applications) and the launchd agent that runs it. Rebuilding changes the ad-hoc
# signature: macOS then asks for the microphone (and Accessibility for the paste) again.
set -euo pipefail
D=$(cd "$(dirname "$0")" && pwd)
APP="${1:-$HOME/Applications/HandyStream.app}"
mkdir -p "$APP/Contents/MacOS"
cp "$D/Info.plist" "$APP/Contents/Info.plist"
clang -O2 -Wall -o "$APP/Contents/MacOS/HandyStream" "$D/launcher.c"
codesign -s - -f --identifier local.handy-stream "$APP"
sed "s#@APP@#$APP#" "$D/local.handy-stream.plist" > "${2:-$HOME/Library/LaunchAgents/local.handy-stream.plist}"
echo "built $APP"
