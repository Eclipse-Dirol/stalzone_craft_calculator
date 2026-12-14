"""Line icons from the reference UI, rendered from SVG paths."""

from __future__ import annotations

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QGuiApplication, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

ICON_PATHS = {
    "med": "M4 7h16v13H4z M9 7V4h6v3 M12 10v7 M8.5 13.5h7",
    "roll": "M7 5h10v14H7z M7 9h10 M7 15h10 M12 11v2",
    "vial": (
        "M10 3h4 M10.5 3v6L6 19a1.5 1.5 0 0 0 1.4 2h9.2a1.5 1.5 0 0 0 1.4-2"
        "l-4.5-10V3 M8 15h8"
    ),
    "ammo": "M6 21V10l2-6 2 6v11z M14 21V10l2-6 2 6v11z",
    "tool": (
        "M14.5 5a4.5 4.5 0 0 0-5 6L3 17.5 6.5 21l6.5-6.5a4.5 4.5 0 0 0 6-5"
        "l-3 3-3.500-.500-.500-3.500z"
    ),
    "cell": "M7 6h10v15H7z M10 3h4v3 M13 9l-3 5h4l-3 5",
    "filter": "M5 5h14l-5 7v7l-4-2v-5z",
    "box": "M4 8l8-4 8 4v9l-8 4-8-4z M4 8l8 4 8-4 M12 12v9",
    "plus": "M12 4v16 M4 12h16",
}

_CACHE: dict[tuple[str, str, int, float], QPixmap] = {}


def icon_pixmap(name: str, color: str, size: int, stroke: float = 1.4) -> QPixmap:
    key = (name, color, size, stroke)
    cached = _CACHE.get(key)
    if cached is not None:
        return cached

    path = ICON_PATHS.get(name, ICON_PATHS["box"])
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="{stroke}" stroke-linecap="round" '
        f'stroke-linejoin="round"><path d="{path}"/></svg>'
    )
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))

    screen = QGuiApplication.primaryScreen()
    ratio = screen.devicePixelRatio() if screen is not None else 1.0
    pixmap = QPixmap(int(round(size * ratio)), int(round(size * ratio)))
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    renderer.render(painter)
    painter.end()
    pixmap.setDevicePixelRatio(ratio)

    _CACHE[key] = pixmap
    return pixmap
