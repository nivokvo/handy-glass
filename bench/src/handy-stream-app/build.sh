#!/bin/bash
# Builds HandyStream.app (default ~/Applications) and the launchd agent that runs it. Rebuilding changes the ad-hoc
# signature: macOS then asks for the microphone (and Accessibility for the paste) again.
set -euo pipefail
D=$(cd "$(dirname "$0")" && pwd)
APP="${1:-$HOME/Applications/HandyStream.app}"
PLIST="${2:-$HOME/Library/LaunchAgents/local.handy-stream.plist}"
mkdir -p "$APP/Contents/MacOS" "$(dirname "$PLIST")" "$HOME/Library/Logs"
cp "$D/Info.plist" "$APP/Contents/Info.plist"
clang -O2 -Wall -o "$APP/Contents/MacOS/HandyStream" "$D/launcher.c"
codesign -s - -f --identifier local.handy-stream "$APP"
plutil -insert ProgramArguments.0 -string "$APP/Contents/MacOS/HandyStream" -o "$PLIST" "$D/local.handy-stream.plist"
plutil -replace StandardErrorPath -string "$HOME/Library/Logs/handy-stream.err" "$PLIST"
echo "built $APP"
