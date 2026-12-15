"""Entry point used by PyInstaller builds (``python -m`` equivalent)."""

from __future__ import annotations

import sys

from stalzone_calc.app import main

if __name__ == "__main__":
    sys.exit(main())
