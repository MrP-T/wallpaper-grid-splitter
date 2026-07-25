#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

PYTHON_BIN="${PYTHON_BIN:-python3}"
VENV_DIR="${VENV_DIR:-.venv}"

if [[ ! -d "$VENV_DIR" ]]; then
  "$PYTHON_BIN" -m venv "$VENV_DIR"
fi

# shellcheck source=/dev/null
source "$VENV_DIR/bin/activate"

python -m pip install --upgrade pip
python -m pip install -r requirements-build.txt

rm -rf build dist

python -m PyInstaller --clean --noconfirm WallpaperGridSplitter.spec

APPIMAGE_ROOT="dist/appimage/WallpaperGridSplitter.AppDir"
mkdir -p "$APPIMAGE_ROOT/usr/bin" "$APPIMAGE_ROOT/usr/share/applications" "$APPIMAGE_ROOT/usr/share/icons/hicolor/scalable/apps"

cp "dist/Wallpaper Grid Splitter" "$APPIMAGE_ROOT/usr/bin/wallpaper-grid-splitter"
cp "packaging/linux/wallpaper-grid-splitter.desktop" "$APPIMAGE_ROOT/usr/share/applications/wallpaper-grid-splitter.desktop"
cp "packaging/linux/wallpaper-grid-splitter.desktop" "$APPIMAGE_ROOT/wallpaper-grid-splitter.desktop"

if [[ -f "assets/icon.png" ]]; then
  mkdir -p "$APPIMAGE_ROOT/usr/share/icons/hicolor/256x256/apps"
  cp "assets/icon.png" "$APPIMAGE_ROOT/usr/share/icons/hicolor/256x256/apps/wallpaper-grid-splitter.png"
  cp "assets/icon.png" "$APPIMAGE_ROOT/wallpaper-grid-splitter.png"
else
  mkdir -p "$APPIMAGE_ROOT/usr/share/icons/hicolor/scalable/apps"
  cp "assets/icon.svg" "$APPIMAGE_ROOT/usr/share/icons/hicolor/scalable/apps/wallpaper-grid-splitter.svg"
  cp "assets/icon.svg" "$APPIMAGE_ROOT/wallpaper-grid-splitter.svg"
  echo "Warning: assets/icon.png is missing; using assets/icon.svg for AppImage staging."
  echo "Add assets/icon.png before final Linux release packaging."
fi

cat > "$APPIMAGE_ROOT/AppRun" <<'EOF'
#!/usr/bin/env bash
HERE="$(dirname "$(readlink -f "$0")")"
exec "$HERE/usr/bin/wallpaper-grid-splitter" "$@"
EOF
chmod +x "$APPIMAGE_ROOT/AppRun"

echo "Standalone executable created at: dist/Wallpaper Grid Splitter"
echo "AppImage staging directory prepared at: $APPIMAGE_ROOT"
echo "To create an AppImage, install appimagetool and run:"
echo "  appimagetool $APPIMAGE_ROOT dist/WallpaperGridSplitter-2.0-x86_64.AppImage"
