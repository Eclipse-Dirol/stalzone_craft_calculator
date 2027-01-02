"""Craft graph with the force layout, dragging and buy/craft toggling."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget

from .theme import ACCENT, BORDER, TEXT, font

CANVAS_WIDTH = 552
CANVAS_HEIGHT = 450
NODE_HALF_WIDTH = 85
NODE_TOP = 15
NODE_HEIGHT = 90
LABEL_WIDTH = 170
TITLE_FONT_SIZE = 14
SUB_FONT_SIZE = 12
TITLE_FLAGS = int(
    Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop
) | int(Qt.TextFlag.TextWordWrap)
TEXT_FLAGS = int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)


class GraphView(QWidget):
    """Interactive graph widget mirroring the reference canvas."""

    toggled = Signal(int)

    def __init__(self, positions: dict, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(CANVAS_WIDTH, CANVAS_HEIGHT)
        self.setMouseTracking(True)
        self.setStyleSheet("background: transparent;")
        self._positions = positions
        self._graph: dict | None = None
        self._nodes: dict[int, dict] = {}
        self._order: list[int] = []
        self._edges: list[tuple[int, int]] = []
        self._root = 0
        self._auto: dict[int, tuple[float, float]] = {}
        self._neighbors: dict[int, set[int]] = {}
        self._hover: int | None = None
        self._drag: dict | None = None
        self._pending_click: int | None = None

    # ------------------------------------------------------------------ data

    def set_graph(self, graph: dict) -> None:
        self._graph = graph
        self._nodes = {node["id"]: node for node in graph["nodes"]}
        self._order = list(graph["order"])
        self._edges = [tuple(edge) for edge in graph["edges"]]
        self._root = graph["root"]
        self._auto = graph["positions"]
        self._neighbors = {item_id: set() for item_id in self._nodes}
        for first, second in self._edges:
            self._neighbors[first].add(second)
            self._neighbors[second].add(first)
        if self._hover not in self._nodes:
            self._hover = None
        self._drag = None
        self._pending_click = None
        self.update()

    def _pos(self, item_id: int) -> tuple[float, float]:
        return self._positions.get((self._root, item_id), self._auto[item_id])

    def _node_at(self, point: QPointF) -> int | None:
        if self._graph is None:
            return None
        for item_id in reversed(self._order):
            x, y = self._pos(item_id)
            rect = QRectF(
                x - NODE_HALF_WIDTH, y - NODE_TOP, NODE_HALF_WIDTH * 2, NODE_HEIGHT
            )
            if rect.contains(point):
                return item_id
        return None

    def _circle_at(self, point: QPointF) -> int | None:
        if self._graph is None:
            return None
        for item_id in reversed(self._order):
            x, y = self._pos(item_id)
            radius = self._nodes[item_id]["size"] / 2.0 + 3.0
            if math.hypot(point.x() - x, point.y() - y) <= radius:
                return item_id
        return None

    def _is_near(self, item_id: int) -> bool:
        if self._hover is None:
            return True
        return item_id == self._hover or item_id in self._neighbors.get(self._hover, set())

    # ---------------------------------------------------------------- paint

    def paintEvent(self, _event) -> None:  # noqa: N802 - Qt naming
        if self._graph is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        title_font = font(TITLE_FONT_SIZE, 600)
        sub_font = font(SUB_FONT_SIZE)
        title_metrics = QFontMetrics(title_font)

        for first, second in self._edges:
            start = QPointF(*self._pos(first))
            end = QPointF(*self._pos(second))
            lit = self._hover in (first, second)
            if lit:
                color = ACCENT
            elif self._hover is not None:
                color = BORDER
            else:
                color = "#4a5160"
            painter.setPen(QPen(QColor(color), 1))
            painter.drawLine(start, end)

        for item_id in self._order:
            node = self._nodes[item_id]
            x, y = self._pos(item_id)
            painter.setOpacity(1.0 if self._is_near(item_id) else 0.35)

            radius = node["size"] / 2.0
            if node.get("root"):
                glow_radius = radius + 18
                glow = QRadialGradient(QPointF(x, y), glow_radius)
                color = QColor(node["fill"])
                core = QColor(color)
                core.setAlpha(130)
                middle = QColor(color)
                middle.setAlpha(50)
                outer = QColor(color)
                outer.setAlpha(0)
                glow.setColorAt(0.0, core)
                glow.setColorAt(radius / glow_radius, core)
                glow.setColorAt(
                    min(0.85, (radius + 7) / glow_radius), middle
                )
                glow.setColorAt(1.0, outer)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(glow)
                painter.drawEllipse(
                    QPointF(x, y), glow_radius, glow_radius
                )

            painter.setBrush(QColor(node["fill"]))
            if node["ring"]:
                painter.setPen(QPen(QColor(ACCENT), 3))
            else:
                painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QPointF(x, y), radius, radius)

            title_box = QRectF(
                x - LABEL_WIDTH / 2, y + 16, LABEL_WIDTH, 46
            )
            title_bounds = title_metrics.boundingRect(
                QRect(0, 0, LABEL_WIDTH, 200), TITLE_FLAGS, node["title"]
            )
            title_height = min(
                title_box.height(),
                max(title_metrics.height(), title_bounds.height()) + 2,
            )
            painter.setPen(QColor(TEXT))
            painter.setFont(title_font)
            painter.drawText(
                QRectF(title_box.x(), title_box.y(), LABEL_WIDTH, title_height),
                TITLE_FLAGS,
                node["title"],
            )
            painter.setPen(QColor(node["sub_color"]))
            painter.setFont(sub_font)
            painter.drawText(
                QRectF(
                    x - LABEL_WIDTH / 2,
                    title_box.y() + title_height + 1,
                    LABEL_WIDTH,
                    16,
                ),
                TEXT_FLAGS,
                node["sub"],
            )

        painter.setOpacity(1.0)

    # ---------------------------------------------------------------- mouse

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt naming
        if event.button() != Qt.MouseButton.LeftButton or self._graph is None:
            return
        item_id = self._node_at(event.position())
        if item_id is None:
            return
        self._hover = item_id
        self._pending_click = None
        circle_id = self._circle_at(event.position())
        if circle_id is None:
            if self._nodes[item_id]["can_toggle"]:
                self._pending_click = item_id
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.update()
            return
        self._drag = {
            "id": circle_id,
            "mouse": event.position(),
            "start": self._pos(circle_id),
            "moved": False,
            "can": self._nodes[circle_id]["can_toggle"],
        }
        self.setCursor(Qt.CursorShape.ClosedHandCursor)
        self.update()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 - Qt naming
        if self._graph is None:
            return
        if self._drag is not None:
            delta = event.position() - self._drag["mouse"]
            if not self._drag["moved"] and math.hypot(delta.x(), delta.y()) < 4:
                return
            self._drag["moved"] = True
            x = min(462.0, max(90.0, self._drag["start"][0] + delta.x()))
            y = min(370.0, max(20.0, self._drag["start"][1] + delta.y()))
            self._positions[(self._root, self._drag["id"])] = (x, y)
            self.update()
            return

        item_id = self._node_at(event.position())
        if item_id != self._hover:
            self._hover = item_id
            self.update()
        circle_id = self._circle_at(event.position())
        self.setCursor(
            Qt.CursorShape.OpenHandCursor
            if circle_id is not None
            else Qt.CursorShape.ArrowCursor
        )

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - Qt naming
        drag = self._drag
        pending_click = self._pending_click
        self._drag = None
        self._pending_click = None
        self.setCursor(Qt.CursorShape.ArrowCursor)
        if drag is not None and not drag["moved"] and drag["can"]:
            self.toggled.emit(drag["id"])
        elif pending_click is not None:
            self.toggled.emit(pending_click)
        self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802 - Qt naming
        self._drag = None
        self._pending_click = None
        self._hover = None
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.update()
        super().leaveEvent(event)
