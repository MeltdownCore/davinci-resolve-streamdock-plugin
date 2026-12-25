#!/bin/bash
set -u

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ZIP="$SCRIPT_DIR/release/DaVinci-Resolve-Shortcuts.zip"
DEST="$HOME/Library/Application Support/HotSpot/StreamDock/plugins"
PLUGIN="$DEST/com.freebuff.streamdock.davinci.sdPlugin"

pause() {
  read -r -p "Press Enter to close..." _ || true
}

echo "============================================================"
echo " DaVinci Resolve Shortcuts - Stream Controller plugin"
echo "============================================================"
echo ""

if [ ! -f "$ZIP" ]; then
  echo "[ERROR] Installer archive was not found:"
  echo "  $ZIP"
  echo "Keep install-mac.command in the project folder next to the release folder."
  echo ""
  pause
  exit 1
fi

if ! command -v unzip >/dev/null 2>&1; then
  echo "[ERROR] The unzip tool was not found on this Mac."
  echo ""
  pause
  exit 1
fi

mkdir -p "$DEST" || { echo "[ERROR] Could not create $DEST"; pause; exit 1; }

if [ -d "$PLUGIN" ]; then
  echo "Removing the previous installation..."
  rm -rf "$PLUGIN" || { echo "[ERROR] Could not replace the old plugin folder. Quit Stream Controller and try again."; pause; exit 1; }
fi

echo "Installing to:"
echo "  $PLUGIN"
echo ""

if ! /usr/bin/unzip -q -o "$ZIP" -d "$DEST"; then
  echo "[ERROR] The archive could not be extracted."
  echo ""
  pause
  exit 1
fi

if [ ! -f "$PLUGIN/manifest.json" ]; then
  echo "[ERROR] Install failed: manifest.json was not found after extraction."
  echo ""
  pause
  exit 1
fi

echo "Installed successfully."
echo ""
echo "Next steps:"
echo "  1. Quit Stream Controller completely, including its menu-bar icon."
echo "  2. Reopen Stream Controller."
echo "  3. Grant Accessibility and Automation permissions if macOS asks."
echo "  4. Find the \"DaVinci Resolve\" category in the action list."
echo "  5. Drag shortcut keys onto your deck and start Resolve."
echo ""
pause
exit 0
