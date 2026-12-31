"""Reusable widgets: cards, numeric inputs, pickers and layout helpers."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QRectF, QRegularExpression, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QRegularExpressionValidator
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .icons import icon_pixmap
from .theme import (
    ACCENT,
    MUTED,
    MUTED_2,
    TEXT,
    font,
    label,
    wrap_two_lines,
)


def hline() -> QFrame:
    line = QFrame()
    line.setFixedHeight(1)
    line.setStyleSheet("background: #2a2f3a; border: 0;")
    return line


def ghost_button(text: str, height: int = 34, min_width: int = 0) -> QPushButton:
    button = QPushButton(text)
    button.setObjectName("Ghost")
    button.setFixedHeight(height)
    if min_width:
        button.setMinimumWidth(min_width)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    return button


def accent_button(text: str, height: int = 42, min_width: int = 0) -> QPushButton:
    button = QPushButton(text)
    button.setObjectName("Accent")
    button.setFixedHeight(height)
    if min_width:
        button.setMinimumWidth(min_width)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    return button


def flat_button(text: str, width: int, height: int, font_size: int = 18) -> QPushButton:
    button = QPushButton(text)
    button.setObjectName("Flat")
    button.setFixedSize(width, height)
    button.setFont(font(font_size))
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    return button


def step_button(text: str, width: int = 36, height: int = 34) -> QPushButton:
    button = QPushButton(text)
    button.setObjectName("Step")
    button.setFixedSize(width, height)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    return button


class NumberInput(QLineEdit):
    """Digits-only centered input that reports an integer value."""

    valueChanged = Signal(int)
    MAX_DIGITS = 9

    def __init__(self, value: int = 0, height: int = 34, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setValidator(QRegularExpressionValidator(QRegularExpression(r"\d{0,9}"), self))
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedHeight(height)
        self.setMaxLength(self.MAX_DIGITS)
        self.textChanged.connect(self._on_text)
        self.set_value(value)

    def value(self) -> int:
        text = self.text().strip()
        return int(text) if text else 0

    def set_value(self, value: int) -> None:
        self.blockSignals(True)
        self.setText(str(int(value)))
        self.blockSignals(False)

    def _on_text(self, _text: str) -> None:
        self.valueChanged.emit(self.value())


class GroupedNumberInput(QLineEdit):
    """Editable integer input that groups thousands with spaces."""

    valueChanged = Signal(int)
    MAX_DIGITS = 9

    def __init__(self, value: int = 0, height: int = 34, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedHeight(height)
        self.setMaxLength(self.MAX_DIGITS * 2)
        self._value = 0
        self.textEdited.connect(self._on_edited)
        self.set_value(value)

    def value(self) -> int:
        return self._value

    @staticmethod
    def _format(value: int) -> str:
        return f"{int(value):,}".replace(",", " ")

    def set_value(self, value: int) -> None:
        self._value = max(0, int(value))
        self.blockSignals(True)
        self.setText(self._format(self._value))
        self.blockSignals(False)

    def _on_edited(self, text: str) -> None:
        digits = "".join(char for char in text if char.isdigit())
        digits = digits[: self.MAX_DIGITS]
        cursor = self.cursorPosition()
        digits_left = sum(1 for char in text[:cursor] if char.isdigit())

        value = int(digits) if digits else 0
        formatted = self._format(value) if digits else ""
        if formatted != text:
            self.blockSignals(True)
            self.setText(formatted)
            self.blockSignals(False)

        if digits_left <= 0:
            position = 0
        else:
            position = len(formatted)
            seen = 0
            for index, char in enumerate(formatted):
                if char.isdigit():
                    seen += 1
                    if seen == digits_left:
                        position = index + 1
                        break
        self.setCursorPosition(min(position, len(formatted)))

        if value != self._value:
            self._value = value
            self.valueChanged.emit(value)


class Card(QFrame):
    """Card frame with a colored neon glow around the item color."""

    def __init__(
        self,
        accent: str | None = None,
        active: bool = False,
        accent_inset: int = 16,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._accent = accent
        self._accent_inset = accent_inset
        self.setObjectName("CardActive" if active else "Card")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        if accent:
            glow = QGraphicsDropShadowEffect(self)
            glow_color = QColor(accent)
            glow_color.setAlpha(170)
            glow.setColor(glow_color)
            glow.setBlurRadius(26.0)
            glow.setOffset(0.0, 0.0)
            self.setGraphicsEffect(glow)

    def set_active(self, active: bool) -> None:
        name = "CardActive" if active else "Card"
        if self.objectName() != name:
            self.setObjectName(name)
            self.style().unpolish(self)
            self.style().polish(self)
            self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().paintEvent(event)
        if not self._accent:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        base = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        radius = 11.5
        for width, alpha in ((7.0, 24), (4.2, 52), (2.2, 110), (1.2, 210)):
            pen_color = QColor(self._accent)
            pen_color.setAlpha(alpha)
            pen = QPen(pen_color)
            pen.setWidthF(width)
            painter.setPen(pen)
            inset = width / 2.0
            rect = base.adjusted(inset, inset, -inset, -inset)
            corner = max(1.0, radius - inset)
            painter.drawRoundedRect(rect, corner, corner)


class OverlayHost(QWidget):
    """Container that shows one child overlay stretched over its whole area."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._overlay: QWidget | None = None
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(0)

    def add_content(self, widget: QWidget) -> None:
        self._layout.addWidget(widget)

    def set_overlay(self, overlay: QWidget) -> None:
        self._overlay = overlay
        overlay.setParent(self)
        overlay.hide()

    def show_overlay(self) -> None:
        if self._overlay is None:
            return
        self._overlay.setGeometry(self.rect())
        self._overlay.show()
        self._overlay.raise_()

    def hide_overlay(self) -> None:
        if self._overlay is not None:
            self._overlay.hide()

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().resizeEvent(event)
        if self._overlay is not None:
            self._overlay.setGeometry(self.rect())


class WrapLabel(QLabel):
    """Label that balances its text into two lines when it does not fit."""

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self._raw_text = text
        self.setWordWrap(True)
        self.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred
        )
        self.setToolTip(text)

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().resizeEvent(event)
        self._refresh_text()

    def _refresh_text(self) -> None:
        wrapped = wrap_two_lines(
            self._raw_text, self.fontMetrics(), max(1, self.width())
        )
        if self.text() != wrapped:
            self.setText(wrapped)


class ItemPicker(QWidget):
    """Overlay with a grid of pickable items."""

    itemChosen = Signal(int)
    searchChanged = Signal(str)

    def __init__(
        self,
        columns: int = 8,
        row_height: int = 120,
        icon_size: int = 40,
        searchable: bool = False,
        title: str = "Выберите предмет",
        close_height: int = 36,
        icon_stroke: float = 1.4,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("Overlay")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._columns = columns
        self._row_height = row_height
        self._icon_size = icon_size
        self._icon_stroke = icon_stroke

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(12)

        header = QHBoxLayout()
        header.setSpacing(10)
        self.search: QLineEdit | None = None
        if searchable:
            self.search = QLineEdit()
            self.search.setPlaceholderText("Поиск предмета…")
            self.search.setFixedHeight(36)
            self.search.textChanged.connect(self.searchChanged)
            header.addWidget(self.search, 1)
        else:
            header.addWidget(label(title, 14, TEXT, 700))
            header.addStretch(1)
        close = ghost_button("Закрыть", close_height)
        close.clicked.connect(self.hide)
        header.addWidget(close)
        root.addLayout(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.viewport().setStyleSheet("background: transparent;")
        content = QWidget()
        content.setStyleSheet("background: transparent;")
        self.grid = QGridLayout(content)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(10)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop)
        for column in range(columns):
            self.grid.setColumnStretch(column, 1)
        scroll.setWidget(content)
        root.addWidget(scroll, 1)

    def clear_search(self) -> None:
        if self.search is not None:
            self.search.blockSignals(True)
            self.search.clear()
            self.search.blockSignals(False)

    def set_items(self, entries: list[tuple[int, str, str, str]]) -> None:
        clear_layout(self.grid)
        if not entries:
            empty = label("Ничего не найдено", 13, MUTED, 400, Qt.AlignmentFlag.AlignCenter)
            self.grid.addWidget(empty, 0, 0, 1, self._columns)
            return

        for index, (item_id, name, icon, color) in enumerate(entries):
            button = QPushButton()
            button.setObjectName("PickerItem")
            button.setFixedHeight(self._row_height)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            layout = QVBoxLayout(button)
            layout.setContentsMargins(6, 6, 6, 6)
            layout.setSpacing(8)

            icon_label = QLabel()
            icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            icon_label.setPixmap(icon_pixmap(icon, color, self._icon_size, self._icon_stroke))
            name_label = WrapLabel(name)
            name_label.setFont(font(13, 600))
            name_label.setStyleSheet(f"color: {TEXT}; background: transparent;")
            name_label.setAlignment(
                Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter
            )

            layout.addStretch(1)
            layout.addWidget(icon_label, 0, Qt.AlignmentFlag.AlignHCenter)
            layout.addWidget(name_label, 0)
            layout.addStretch(1)
            button.clicked.connect(
                lambda _checked=False, value=item_id: self.itemChosen.emit(value)
            )
            self.grid.addWidget(button, index // self._columns, index % self._columns)


class FlowLayout(QLayout):
    """Minimal flow layout, used for the shopping chips."""

    def __init__(self, parent: QWidget | None = None, spacing: int = 6) -> None:
        super().__init__(parent)
        self._items: list = []
        self._spacing = spacing
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item) -> None:  # noqa: N802 - Qt naming
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int):  # noqa: N802 - Qt naming
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index: int):  # noqa: N802 - Qt naming
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self):  # noqa: N802 - Qt naming
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:  # noqa: N802 - Qt naming
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802 - Qt naming
        return self._do_layout(QRect(0, 0, width, 0), test_only=True)

    def setGeometry(self, rect: QRect) -> None:  # noqa: N802 - Qt naming
        super().setGeometry(rect)
        self._do_layout(rect, test_only=False)

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt naming
        return self.minimumSize()

    def minimumSize(self) -> QSize:  # noqa: N802 - Qt naming
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        margins = self.contentsMargins()
        return size + QSize(
            margins.left() + margins.right(), margins.top() + margins.bottom()
        )

    def _do_layout(self, rect: QRect, test_only: bool) -> int:
        margins = self.contentsMargins()
        area = rect.adjusted(
            margins.left(), margins.top(), -margins.right(), -margins.bottom()
        )
        x, y = area.x(), area.y()
        line_height = 0
        for item in self._items:
            hint = item.sizeHint()
            next_x = x + hint.width() + self._spacing
            if next_x - self._spacing > area.right() and line_height > 0:
                x = area.x()
                y = y + line_height + self._spacing
                next_x = x + hint.width() + self._spacing
                line_height = 0
            if not test_only:
                item.setGeometry(QRect(QPoint(x, y), hint))
            x = next_x
            line_height = max(line_height, hint.height())
        return y + line_height - rect.y() + margins.bottom()


def clear_layout(layout: QLayout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.setParent(None)
            widget.deleteLater()
            continue
        child = item.layout()
        if child is not None:
            clear_layout(child)


def add_tile(
    height: int, icon_size: int = 64, text_size: int = 15, width: int | None = None
) -> QPushButton:
    """Dashed 'Add' tile used in the buyout and craft grids."""
    button = QPushButton()
    button.setObjectName("AddTile")
    button.setFixedHeight(height)
    if width is not None:
        button.setFixedWidth(width)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    layout = QVBoxLayout(button)
    layout.setSpacing(10)
    layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

    icon_label = QLabel()
    icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    icon_label.setPixmap(icon_pixmap("plus", ACCENT, icon_size, stroke=2.0))
    caption = label("Добавить", text_size, MUTED_2, 600, Qt.AlignmentFlag.AlignCenter)

    layout.addWidget(icon_label, 0, Qt.AlignmentFlag.AlignHCenter)
    layout.addWidget(caption, 0, Qt.AlignmentFlag.AlignHCenter)
    return button


__all__ = [
    "Card",
    "FlowLayout",
    "GroupedNumberInput",
    "ItemPicker",
    "NumberInput",
    "OverlayHost",
    "accent_button",
    "add_tile",
    "clear_layout",
    "flat_button",
    "ghost_button",
    "hline",
    "step_button",
]
