# -*- mode: python ; coding: utf-8 -*-

import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules


block_cipher = None
project_root = Path(SPECPATH)
assets_dir = project_root / "assets"
windows_icon = assets_dir / "icon.ico"
linux_icon = assets_dir / "icon.png"
icon_path = None
if windows_icon.exists():
    icon_path = str(windows_icon)
elif linux_icon.exists():
    icon_path = str(linux_icon)
else:
    print(
        "Warning: no platform icon file found. "
        "Add assets/icon.ico for Windows or assets/icon.png for Linux. "
        "PyInstaller will use its default icon for this build."
    )

version_file = "packaging/windows_version_info.txt" if sys.platform == "win32" else None

datas = []
datas += collect_data_files("tkinterdnd2")
if assets_dir.exists():
    datas.append((str(assets_dir), "assets"))

hiddenimports = collect_submodules("PIL")
hiddenimports += collect_submodules("tkinterdnd2")


a = Analysis(
    ["main.py"],
    pathex=[str(project_root)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "pytest",
        "unittest",
        "test_main",
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="Wallpaper Grid Splitter",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=icon_path,
    version=version_file,
)
