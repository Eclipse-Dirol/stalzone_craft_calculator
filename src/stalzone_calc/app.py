"""Application entry point."""

from __future__ import annotations

import sys

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication, QMessageBox

from .core.catalog import CatalogError, CatalogStore
from .ui.main_window import MainWindow
from .ui.theme import QSS


def main() -> int:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    font = QFont("Segoe UI")
    font.setPixelSize(14)
    app.setFont(font)
    app.setStyleSheet(QSS)

    store = CatalogStore()
    try:
        window = MainWindow(store)
    except CatalogError as error:
        QMessageBox.critical(None, "Ошибка каталога", str(error))
        return 1

    window.show()
    return app.exec()
