# Application Icons

This directory contains application artwork used by packaged builds.

Current files:

- `icon.svg` - source/scalable icon artwork. Keep this as the editable master.

Add these platform-specific files before final release packaging:

- `icon.ico` - Windows executable and installer icon.
- `icon.png` - Linux desktop/AppImage icon, recommended 256x256 PNG.

If `icon.ico` or `icon.png` is missing, the build scripts/spec will warn. The
Windows executable may fall back to PyInstaller's default icon until
`assets/icon.ico` is provided.
