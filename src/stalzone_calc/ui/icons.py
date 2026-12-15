"""Icon rendering: bundled SVG line icons or real item images from ``data/icons/``."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QGuiApplication, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from ..core.paths import resource_dir

DATA_DIR = resource_dir()
ICONS_DIR = DATA_DIR / "icons"
IMAGE_SUFFIXES = (".png", ".webp", ".jpg", ".jpeg")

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


def is_image_reference(name: str) -> bool:
    """True when ``name`` looks like an image file instead of an SVG icon id."""
    return name.lower().endswith(IMAGE_SUFFIXES)


def resolve_image(name: str) -> Path | None:
    """Finds an item image under ``data/icons/`` or ``data/``; ``None`` when missing."""
    path = Path(name)
    if path.is_absolute():
        return path if path.is_file() else None
    for base in (ICONS_DIR, DATA_DIR):
        candidate = base / path
        if candidate.is_file():
            return candidate
    return None


def icon_pixmap(name: str, color: str, size: int, stroke: float = 1.4) -> QPixmap:
    key = (name, color, size, stroke)
    cached = _CACHE.get(key)
    if cached is not None:
        return cached

    if is_image_reference(name):
        pixmap = _image_pixmap(name, size)
    else:
        pixmap = _glyph_pixmap(name, color, size, stroke)

    _CACHE[key] = pixmap
    return pixmap


def _ratio() -> float:
    screen = QGuiApplication.primaryScreen()
    return screen.devicePixelRatio() if screen is not None else 1.0


def _glyph_pixmap(name: str, color: str, size: int, stroke: float) -> QPixmap:
    path = ICON_PATHS.get(name, ICON_PATHS["box"])
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="{stroke}" stroke-linecap="round" '
        f'stroke-linejoin="round"><path d="{path}"/></svg>'
    )
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))

    ratio = _ratio()
    pixmap = QPixmap(int(round(size * ratio)), int(round(size * ratio)))
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    renderer.render(painter)
    painter.end()
    pixmap.setDevicePixelRatio(ratio)
    return pixmap


def _image_pixmap(name: str, size: int) -> QPixmap:
    ratio = _ratio()
    source = resolve_image(name)
    if source is None:
        return _glyph_pixmap("box", "#8b919c", size, 1.4)

    image = QPixmap(str(source))
    if image.isNull():
        return _glyph_pixmap("box", "#8b919c", size, 1.4)

    target = int(round(size * ratio))
    scaled = image.scaled(
        target,
        target,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    pixmap = QPixmap(target, target)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    painter.drawPixmap(
        (target - scaled.width()) // 2,
        (target - scaled.height()) // 2,
        scaled,
    )
    painter.end()
    pixmap.setDevicePixelRatio(ratio)
    return pixmap


__all__ = [
    "DATA_DIR",
    "ICONS_DIR",
    "ICON_PATHS",
    "icon_pixmap",
    "is_image_reference",
    "resolve_image",
]