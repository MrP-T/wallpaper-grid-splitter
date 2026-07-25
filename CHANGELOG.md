# Changelog

All notable changes to Wallpaper Grid Splitter will be documented in this file.

## Version 2.0

Initial public release candidate.

### Added

- Automatic grid detection for wallpaper collage images.
- Supported grid layouts: 2x2, 2x3, 3x2, 3x3, and 4x4.
- Full-resolution divider-band analysis for horizontal and vertical dividers.
- Divider width measurement and divider-band removal.
- Pixel-accurate crop boundaries based on detected divider positions.
- Manual grid selection fallback.
- Drag-and-drop image support through `tkinterdnd2`.
- Live preview with manual or detected grid lines.
- PNG export with saved tile dimensions in completion messages.
- Batch folder processing with low-confidence automatic detections skipped for review.
- PyInstaller packaging configuration for standalone desktop builds.
- Linux build script with AppImage staging preparation.
- Windows build script and Inno Setup installer preparation.

### Notes

- Packaged builds store settings in the operating-system user configuration
  directory instead of the application install directory.
- Platform release icons should be provided as `assets/icon.ico` for Windows
  and `assets/icon.png` for Linux before publishing final binaries.
