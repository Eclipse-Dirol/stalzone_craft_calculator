"""Colors, fonts and the global Qt stylesheet."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QFontMetrics
from PySide6.QtWidgets import QLabel, QWidget

BG = "#111318"
HEADER_BG = "#16181e"
PANEL_BG = "#171a21"
CARD_BG = "#1a1d25"
CARD_ACTIVE_BG = "#232834"
BORDER = "#262a33"
CARD_BORDER = "#2a2f3a"
INPUT_BG = "#111318"
INPUT_BORDER = "#2c313c"
TEXT = "#eef0f3"
MUTED = "#8b919c"
MUTED_2 = "#a7adb8"
ACCENT = "#e8a83a"
ACCENT_HOVER = "#f4bd5c"
GREEN = "#4fd88a"
RED = "#f0605d"

QSS = """
QWidget {
    font-family: "Segoe UI";
    color: #eef0f3;
}
QMainWindow, #Root { background: #111318; }
#Header { background: #16181e; border-bottom: 1px solid #262a33; }
#Footer, #Panel { background: #171a21; border: 1px solid #262a33; border-radius: 14px; }
#Card { background: #1a1d25; border: 1px solid #2a2f3a; border-radius: 12px; }
#CardActive { background: #232834; border: 1px solid #e8a83a; border-radius: 12px; }
#Overlay { background: #171a21; border: 1px solid #3a404d; border-radius: 14px; }
#AddTile { background: transparent; border: 2px dashed #3a404d; border-radius: 12px; color: #a7adb8; }
#AddTile:hover { border-color: #e8a83a; }
#PickerItem { background: #1f232c; border: 1px solid #2c313c; border-radius: 10px; color: #eef0f3; }
#PickerItem:hover { background: #262b36; border-color: #3a404d; }
#TabBar { background: #111318; border: 1px solid #262a33; border-radius: 12px; }
QPushButton#Tab {
    background: transparent; border: 0; border-radius: 8px;
    color: #8b919c; font-weight: 600;
    padding-left: 20px; padding-right: 20px;
}
QPushButton#Tab:checked { background: #2b303b; color: #ffffff; }
QPushButton#Ghost {
    background: #1f232c; border: 1px solid #2c313c; border-radius: 8px;
    color: #eef0f3; padding-left: 16px; padding-right: 16px;
}
QPushButton#Ghost:hover { background: #262b36; }
QPushButton#Accent {
    background: #e8a83a; border: 0; border-radius: 9px;
    color: #17130a; font-weight: 700; padding-left: 22px; padding-right: 22px;
}
QPushButton#Accent:hover { background: #f4bd5c; }
QPushButton#Flat { background: transparent; border: 0; color: #8b919c; }
QPushButton#Flat:hover { color: #eef0f3; }
QPushButton#Step {
    background: #111318; border: 1px solid #2c313c; border-radius: 8px;
    color: #eef0f3; font-size: 18px;
}
QPushButton#Step:hover { background: #1a1e26; }
QPushButton#BarStep { background: transparent; border: 0; color: #eef0f3; font-size: 18px; }
QPushButton#BarStep:hover { color: #e8a83a; }
QLineEdit {
    background: #111318; border: 1px solid #2c313c; border-radius: 8px;
    color: #eef0f3; font-weight: 600;
    padding-left: 10px; padding-right: 10px;
}
QLineEdit:focus { border: 1px solid #e8a83a; }
QLineEdit#QtyEdit {
    background: transparent; border: 0; border-radius: 0;
    font-size: 14px; font-weight: 700; padding: 0;
}
QLineEdit#QtyEdit:focus {
    background: #1a1d24; border: 1px solid #e8a83a; border-radius: 5px;
}
QScrollArea { background: transparent; border: 0; }
QScrollBar:vertical { background: transparent; width: 6px; margin: 0; }
QScrollBar::handle:vertical { background: #2c313c; border-radius: 3px; min-height: 24px; }
QScrollBar::handle:vertical:hover { background: #3a404d; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QScrollBar:horizontal { background: transparent; height: 6px; margin: 0; }
QScrollBar::handle:horizontal { background: #2c313c; border-radius: 3px; min-width: 24px; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal { background: transparent; }
QLabel { background: transparent; }
QToolTip {
    background: #1f232c; color: #eef0f3;
    border: 1px solid #2c313c; padding: 4px 8px;
}
"""


def font(size: int = 14, weight: int = 400) -> QFont:
    result = QFont("Segoe UI")
    result.setPixelSize(size)
    if weight >= 700:
        result.setWeight(QFont.Weight.Bold)
    elif weight >= 600:
        result.setWeight(QFont.Weight.DemiBold)
    else:
        result.setWeight(QFont.Weight.Normal)
    return result


def label(
    text: str = "",
    size: int = 14,
    color: str = TEXT,
    weight: int = 400,
    align: Qt.AlignmentFlag | None = None,
    wrap: bool = False,
) -> QLabel:
    widget = QLabel(text)
    widget.setFont(font(size, weight))
    widget.setStyleSheet(f"color: {color}; background: transparent;")
    if align is not None:
        widget.setAlignment(align)
    widget.setWordWrap(wrap)
    return widget


def wrap_two_lines(text: str, metrics: QFontMetrics, width: int) -> str:
    """Break a long name into two balanced lines that fit the given width."""
    if metrics.horizontalAdvance(text) <= width:
        return text
    words = text.split()
    if len(words) <= 1:
        return text
    best: tuple[int, int] | None = None
    for index in range(1, len(words)):
        first = " ".join(words[:index])
        second = " ".join(words[index:])
        widest = max(
            metrics.horizontalAdvance(first),
            metrics.horizontalAdvance(second),
        )
        if widest <= width and (best is None or widest < best[0]):
            best = (widest, index)
    if best is None:
        return text
    index = best[1]
    return f"{' '.join(words[:index])}\n{' '.join(words[index:])}"


def section_title(text: str) -> QLabel:
    widget = label(text, 12, MUTED, 700)
    current = widget.font()
    current.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.0)
    widget.setFont(current)
    return widget


def mount(widget: QWidget, parent: QWidget) -> QWidget:
    """Parent helper that keeps the fluent style readable."""
    widget.setParent(parent)
    return widget
