#!/bin/bash
# Replace /Applications/Handy.app with the glass fork build (the original is kept in glass/backup/).
# Build first, then copy the bundle to glass/out/Handy.app (see README).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ORIG="$HERE/backup/Handy.app"
NEW="$HERE/out/Handy.app"
[ -d "$NEW" ] || { echo "no $NEW: build the app first"; exit 1; }
osascript -e 'tell application "Handy" to quit' || true
for _ in $(seq 20); do pgrep -x handy >/dev/null || break; sleep 0.5; done
pgrep -x handy >/dev/null && { echo "Handy did not quit"; exit 1; }
mkdir -p "$(dirname "$ORIG")"
[ -d "$ORIG" ] || ditto /Applications/Handy.app "$ORIG"
rm -rf /Applications/Handy.app
ditto "$NEW" /Applications/Handy.app
# The upstream updater would replace the fork: switch it off for the process, not only in settings.
plutil -replace LSEnvironment -json '{"HANDY_DISABLE_UPDATER":"1"}' /Applications/Handy.app/Contents/Info.plist
xattr -cr /Applications/Handy.app  # iCloud/Finder xattrs make codesign refuse the bundle
# A stable signing identity keeps macOS permissions (Microphone, Accessibility, Input Monitoring) across builds.
# Set HANDY_SIGN_ID to a certificate name or hash; without it the app is signed ad hoc and macOS asks again.
if [ -n "${HANDY_SIGN_ID:-}" ]; then
  codesign --force --deep --sign "$HANDY_SIGN_ID" /Applications/Handy.app
else
  echo "HANDY_SIGN_ID not set: signing ad hoc, macOS will ask for permissions again"
  codesign --force --deep --sign - /Applications/Handy.app
fi
python3 - <<'PY'
import json, os
p = os.path.expanduser("~/Library/Application Support/com.pais.handy/settings_store.json")
if os.path.exists(p):
    d = json.load(open(p))
    d.get("settings", d)["update_checks_enabled"] = False
    json.dump(d, open(p, "w"), indent=2, ensure_ascii=False)
PY
open /Applications/Handy.app --args --start-hidden
echo "Installed. macOS will ask for Microphone again; if the hotkey or paste does nothing, re-enable Handy in System Settings > Privacy > Accessibility and Input Monitoring."
