"""Craft graph with the force layout, dragging and buy/craft toggling."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from .theme import ACCENT, BORDER, TEXT, font

CANVAS_WIDTH = 552
CANVAS_HEIGHT = 450
NODE_HALF_WIDTH = 60
NODE_TOP = 15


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
        self.update()

    def _pos(self, item_id: int) -> tuple[float, float]:
        return self._positions.get((self._root, item_id), self._auto[item_id])

    def _node_at(self, point: QPointF) -> int | None:
        if self._graph is None:
            return None
        for item_id in reversed(self._order):
            x, y = self._pos(item_id)
            rect = QRectF(x - NODE_HALF_WIDTH, y - NODE_TOP, NODE_HALF_WIDTH * 2, 62)
            if rect.contains(point):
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
            painter.setBrush(QColor(node["fill"]))
            if node["ring"]:
                painter.setPen(QPen(QColor(ACCENT), 3))
            else:
                painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QPointF(x, y), radius, radius)

            painter.setPen(QColor(TEXT))
            painter.setFont(font(12, 600))
            painter.drawText(
                QRectF(x - 70, y + 17, 140, 16),
                Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
                node["title"],
            )
            painter.setPen(QColor(node["sub_color"]))
            painter.setFont(font(11))
            painter.drawText(
                QRectF(x - 70, y + 34, 140, 14),
                Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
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
        self._drag = {
            "id": item_id,
            "mouse": event.position(),
            "start": self._pos(item_id),
            "moved": False,
            "can": self._nodes[item_id]["can_toggle"],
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
            x = min(492.0, max(60.0, self._drag["start"][0] + delta.x()))
            y = min(400.0, max(20.0, self._drag["start"][1] + delta.y()))
            self._positions[(self._root, self._drag["id"])] = (x, y)
            self.update()
            return

        item_id = self._node_at(event.position())
        if item_id != self._hover:
            self._hover = item_id
            self.update()
        self.setCursor(
            Qt.CursorShape.OpenHandCursor
            if item_id is not None
            else Qt.CursorShape.ArrowCursor
        )

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - Qt naming
        drag = self._drag
        self._drag = None
        self.setCursor(Qt.CursorShape.ArrowCursor)
        if drag is not None and not drag["moved"] and drag["can"]:
            self.toggled.emit(drag["id"])
        self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802 - Qt naming
        self._drag = None
        self._hover = None
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.update()
        super().leaveEvent(event)
