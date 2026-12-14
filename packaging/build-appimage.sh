#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

export -n PYTHONHOME PYTHONPATH LD_LIBRARY_PATH 2>/dev/null || true
unset PYTHONHOME PYTHONPATH LD_LIBRARY_PATH QT_PLUGIN_PATH
export PYTHONPATH="$ROOT/src"

PYTHON="${PYTHON:-$HOME/.venv/bin/python}"
if [[ ! -x "$PYTHON" ]]; then
  echo "Не найден Python с PyInstaller: $PYTHON" >&2
  exit 1
fi

"$PYTHON" -m unittest discover -s tests -q
"$PYTHON" -m PyInstaller --noconfirm --clean --windowed --onefile \
  --name RDP-Manager \
  --icon resources/rdp-manager.svg \
  --paths src packaging/launcher.py

APPDIR="build/AppDir"
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/bin" "$APPDIR/usr/share/icons/hicolor/scalable/apps"
cp dist/RDP-Manager "$APPDIR/usr/bin/rdp-manager"
cp resources/rdp-manager.svg "$APPDIR/usr/share/icons/hicolor/scalable/apps/rdp-manager.svg"
cp rdp-manager.desktop "$APPDIR/rdp-manager.desktop"
ln -s usr/share/icons/hicolor/scalable/apps/rdp-manager.svg "$APPDIR/rdp-manager.svg"
ln -s rdp-manager.svg "$APPDIR/.DirIcon"
ln -s usr/bin/rdp-manager "$APPDIR/AppRun"

TOOL="${APPIMAGETOOL:-/tmp/appimagetool-x86_64.AppImage}"
if [[ ! -x "$TOOL" ]]; then
  echo "Не найден appimagetool: $TOOL" >&2
  exit 1
fi
ARCH=x86_64 "$TOOL" "$APPDIR" "dist/RDP-Manager-x86_64.AppImage"
printf '\nГотово: %s\n' "$ROOT/dist/RDP-Manager-x86_64.AppImage"
