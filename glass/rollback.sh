#!/bin/bash
# Put the original Handy back (its own signature, so the old permissions apply again).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ORIG="$HERE/backup/Handy.app"
[ -d "$ORIG" ] || { echo "no backup at $ORIG"; exit 1; }
osascript -e 'tell application "Handy" to quit' || true
for _ in $(seq 20); do pgrep -x handy >/dev/null || break; sleep 0.5; done
rm -rf /Applications/Handy.app
ditto "$ORIG" /Applications/Handy.app
open /Applications/Handy.app --args --start-hidden
