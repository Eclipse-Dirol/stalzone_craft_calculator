"""Filesystem locations that work both from source and from a frozen build."""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_DIR_NAME = "StalzoneCraftCalculator"
PACKAGE_NAME = "stalzone_calc"


def is_frozen() -> bool:
    """True inside a PyInstaller (or similar) standalone build."""
    return bool(getattr(sys, "frozen", False))


def resource_dir() -> Path:
    """Read-only data shipped with the app: ``seed.json`` and ``icons/``."""
    if is_frozen():
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
        return base / PACKAGE_NAME / "data"
    return Path(__file__).resolve().parents[1] / "data"


def user_data_dir() -> Path:
    """Writable folder for ``prices.json`` and other user state."""
    if is_frozen():
        appdata = os.environ.get("APPDATA")
        base = Path(appdata) if appdata else Path.home() / ".local" / "share"
        path = base / APP_DIR_NAME
    else:
        path = resource_dir()
    path.mkdir(parents=True, exist_ok=True)
    return path


__all__ = ["APP_DIR_NAME", "is_frozen", "resource_dir", "user_data_dir"]
