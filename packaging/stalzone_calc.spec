# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec: one-file Windows build with catalog and icons inside."""

from pathlib import Path

PROJECT_DIR = Path(SPECPATH).parent  # noqa: F821 - provided by PyInstaller
DATA_DIR = PROJECT_DIR / "src" / "stalzone_calc" / "data"

datas = [(str(DATA_DIR / "seed.json"), "stalzone_calc/data")]
for icon in sorted((DATA_DIR / "icons").glob("*.png")):
    datas.append((str(icon), "stalzone_calc/data/icons"))

a = Analysis(
    [str(PROJECT_DIR / "packaging" / "launcher.py")],
    pathex=[str(PROJECT_DIR / "src")],
    binaries=[],
    datas=datas,
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="StalzoneCraftCalculator",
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
)
