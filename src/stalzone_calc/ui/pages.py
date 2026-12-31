"""The application pages: buyout, craft, prices and profit."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFontMetrics, QGuiApplication
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..core.models import Item
from .graph import GraphView
from .icons import icon_pixmap
from .theme import (
    ACCENT,
    GREEN,
    MUTED,
    MUTED_2,
    RED,
    TEXT,
    font,
    label,
    section_title,
)
from .widgets import (
    Card,
    FlowLayout,
    GroupedNumberInput,
    ItemPicker,
    NumberInput,
    OverlayHost,
    accent_button,
    add_tile,
    clear_layout,
    flat_button,
    ghost_button,
    hline,
    step_button,
)


def _wrap_two_lines(text: str, metrics: QFontMetrics, width: int) -> str:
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


def _scrollable(content: QWidget, hide_bar: bool = False) -> QScrollArea:
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.viewport().setStyleSheet("background: transparent;")
    content.setStyleSheet("background: transparent;")
    if hide_bar:
        scroll.setStyleSheet("QScrollBar:vertical { width: 0px; }")
    scroll.setWidget(content)
    return scroll


# --------------------------------------------------------------------- cards


class GoodsCard(Card):
    deleted = Signal(int)
    priceEdited = Signal(int, int)
    qtyEdited = Signal(int, int)

    def __init__(self, item: Item, price: int, qty: int, sum_text: str) -> None:
        super().__init__(accent=item.color)
        self.item = item
        self._price = price
        self._qty = qty
        self.setFixedHeight(320)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(6)

        center = QVBoxLayout()
        center.setSpacing(10)
        center.addStretch(1)
        icon = QLabel()
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setPixmap(icon_pixmap(item.icon, item.color, 64))
        center.addWidget(icon)
        center.addWidget(
            label(item.name, 16, TEXT, 700, Qt.AlignmentFlag.AlignCenter)
        )
        center.addStretch(1)
        layout.addLayout(center, 1)

        layout.addWidget(label("Цена за 1 шт.", 12, MUTED))
        self.price_input = NumberInput(price)
        self.price_input.valueChanged.connect(
            lambda value: self.priceEdited.emit(item.id, value)
        )
        layout.addWidget(self.price_input)

        layout.addWidget(label("Количество", 12, MUTED))
        stepper = QHBoxLayout()
        stepper.setSpacing(6)
        minus = step_button("−", 36, 34)
        minus.clicked.connect(self._decrease)
        self.qty_input = NumberInput(qty)
        self.qty_input.valueChanged.connect(
            lambda value: self.qtyEdited.emit(item.id, value)
        )
        plus = step_button("+", 36, 34)
        plus.clicked.connect(self._increase)
        stepper.addWidget(minus)
        stepper.addWidget(self.qty_input, 1)
        stepper.addWidget(plus)
        layout.addLayout(stepper)

        layout.addWidget(hline())
        sums = QHBoxLayout()
        sums.addWidget(label("Сумма", 12, MUTED))
        sums.addStretch(1)
        self.sum_label = label(sum_text, 14, item.color, 700)
        sums.addWidget(self.sum_label)
        layout.addLayout(sums)

        self.close_button = flat_button("×", 28, 28, 18)
        self.close_button.setParent(self)
        self.close_button.move(0, 8)
        self.close_button.clicked.connect(lambda: self.deleted.emit(item.id))
        self.close_button.raise_()

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().resizeEvent(event)
        self.close_button.move(self.width() - 34, 8)

    def set_price(self, price: int) -> None:
        if self._price != price:
            self._price = price
            self.price_input.set_value(price)

    def set_qty(self, qty: int) -> None:
        if self._qty != qty:
            self._qty = qty
            self.qty_input.set_value(qty)

    def set_sum_text(self, text: str) -> None:
        self.sum_label.setText(text)

    def _increase(self) -> None:
        self._set_qty(self.qty_input.value() + 1)

    def _decrease(self) -> None:
        self._set_qty(max(0, self.qty_input.value() - 1))

    def _set_qty(self, qty: int) -> None:
        self.qty_input.set_value(qty)
        self.qtyEdited.emit(self.item.id, qty)


class PricesCard(Card):
    priceEdited = Signal(int, int)
    stackQtyEdited = Signal(int, int)

    def __init__(
        self,
        item: Item,
        stack_price: int,
        stack_qty: int,
        unit_price_text: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent=parent)
        self.item = item
        self._stack_price = stack_price
        self._stack_qty = stack_qty
        self.setFixedHeight(206)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(6)

        icon = QLabel()
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setPixmap(icon_pixmap(item.icon, item.color, 40))
        layout.addWidget(icon, 0, Qt.AlignmentFlag.AlignHCenter)

        name = label(item.name, 13, TEXT, 600, Qt.AlignmentFlag.AlignCenter)
        name.setWordWrap(True)
        name.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        layout.addWidget(name)

        row = QHBoxLayout()
        row.setSpacing(8)

        price_col = QVBoxLayout()
        price_col.setSpacing(4)
        price_col.addWidget(label("Цена за стак", 11, MUTED))
        self.price_input = NumberInput(stack_price)
        self.price_input.valueChanged.connect(
            lambda value: self.priceEdited.emit(item.id, value)
        )
        self.price_input.editingFinished.connect(self._finish_price)
        price_col.addWidget(self.price_input)
        row.addLayout(price_col, 1)

        qty_col = QVBoxLayout()
        qty_col.setSpacing(4)
        qty_col.addWidget(label("В стаке, шт", 11, MUTED))
        self.stack_qty_input = NumberInput(stack_qty)
        self.stack_qty_input.valueChanged.connect(
            lambda value: self.stackQtyEdited.emit(item.id, value)
        )
        self.stack_qty_input.editingFinished.connect(self._finish_qty)
        qty_col.addWidget(self.stack_qty_input)
        row.addLayout(qty_col, 1)
        layout.addLayout(row)

        self.unit_label = label(
            unit_price_text, 11, MUTED_2, 600, Qt.AlignmentFlag.AlignCenter
        )
        layout.addWidget(self.unit_label)

    def _finish_price(self) -> None:
        if self.price_input.text().strip():
            return
        self.priceEdited.emit(self.item.id, 0)
        if not self.price_input.text().strip():
            self._stack_price = 0
            self.price_input.set_value(0)

    def _finish_qty(self) -> None:
        if self.stack_qty_input.text().strip():
            return
        self.stackQtyEdited.emit(self.item.id, 0)
        if not self.stack_qty_input.text().strip():
            self._stack_qty = 1
            self.stack_qty_input.set_value(1)

    def set_values(
        self, stack_price: int, stack_qty: int, unit_price_text: str
    ) -> None:
        price_focused = self.price_input.hasFocus()
        if self._stack_price != stack_price and not (
            price_focused and not self.price_input.text().strip()
        ):
            self._stack_price = stack_price
            self.price_input.set_value(stack_price)
        qty_focused = self.stack_qty_input.hasFocus()
        if self._stack_qty != stack_qty and not (
            qty_focused and not self.stack_qty_input.text().strip()
        ):
            self._stack_qty = stack_qty
            self.stack_qty_input.set_value(stack_qty)
        if self.unit_label.text() != unit_price_text:
            self.unit_label.setText(unit_price_text)


class ProfitRow(Card):
    priceEdited = Signal(int, int)
    qtyEdited = Signal(int, int)
    deleted = Signal(int)

    def __init__(
        self,
        item: Item,
        price: int,
        qty: int,
        total_text: str,
    ) -> None:
        super().__init__(accent=item.color, accent_inset=14)
        self.item = item
        self.setFixedHeight(76)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 10, 10, 10)
        layout.setSpacing(12)

        icon = QLabel()
        icon.setFixedSize(44, 44)
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setPixmap(icon_pixmap(item.icon, item.color, 40))
        layout.addWidget(icon)

        self.name_label = label(item.name, 15, TEXT, 600)
        self.name_label.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred
        )
        layout.addWidget(self.name_label, 1)

        layout.addWidget(label("ЦЕНА", 11, MUTED, 700))
        self.price_input = NumberInput(price, 36)
        self.price_input.setFixedWidth(130)
        self.price_input.valueChanged.connect(
            lambda value: self.priceEdited.emit(item.id, value)
        )
        layout.addWidget(self.price_input)

        layout.addWidget(label("КОЛ-ВО", 11, MUTED, 700))
        self.qty_input = NumberInput(qty, 36)
        self.qty_input.setFixedWidth(92)
        self.qty_input.valueChanged.connect(
            lambda value: self.qtyEdited.emit(item.id, value)
        )
        layout.addWidget(self.qty_input)

        total_caption = label(
            "ИТОГОВАЯ\nСТОИМОСТЬ",
            11,
            MUTED,
            700,
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
        )
        total_caption.setFixedWidth(116)
        layout.addWidget(total_caption)

        self.total_input = QLineEdit(total_text)
        self.total_input.setReadOnly(True)
        self.total_input.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.total_input.setFixedSize(150, 36)
        self.total_input.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        layout.addWidget(self.total_input)

        close = flat_button("×", 28, 28, 18)
        close.clicked.connect(lambda: self.deleted.emit(item.id))
        layout.addWidget(close)

        self.set_values(price, qty, total_text)

    def set_values(self, price: int, qty: int, total_text: str) -> None:
        self.price_input.set_value(price)
        self.qty_input.set_value(qty)
        self.total_input.setText(total_text)


class CraftTile(Card):
    chosen = Signal(int)
    removed = Signal(int)
    increased = Signal(int)
    decreased = Signal(int)
    qtyEdited = Signal(int, int)
    qtyCommitted = Signal(int, int)

    def __init__(self, item: Item, qty: int, active: bool = False) -> None:
        super().__init__(accent=item.color, active=active, accent_inset=14)
        self.item = item
        self._last_qty = max(1, int(qty))
        self.setFixedSize(149, 149)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self.remove_button = flat_button("×", 28, 28, 18)
        self.remove_button.setParent(self)
        self.remove_button.move(117, 4)
        self.remove_button.clicked.connect(lambda: self.removed.emit(item.id))
        self.remove_button.raise_()

        self.icon_label = QLabel(self)
        self.icon_label.setGeometry(0, 16, 149, 52)
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.icon_label.setPixmap(icon_pixmap(item.icon, item.color, 50))

        self.name_label = label(
            "",
            13,
            TEXT,
            600,
            Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter,
            wrap=True,
        )
        self.name_label.setParent(self)
        self.name_label.setGeometry(8, 68, 133, 38)
        self.name_label.setText(
            _wrap_two_lines(item.name, self.name_label.fontMetrics(), 133)
        )
        self.name_label.setToolTip(item.name)

        self.qty_bar = QWidget(self)
        self.qty_bar.setObjectName("QtyBar")
        self.qty_bar.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.qty_bar.setGeometry(8, 111, 133, 30)
        self.qty_bar.setStyleSheet(
            "#QtyBar { background: #111318; border: 1px solid #2c313c; "
            "border-radius: 8px; }"
        )
        bar = QHBoxLayout(self.qty_bar)
        bar.setContentsMargins(0, 0, 0, 0)
        bar.setSpacing(0)

        minus = QPushButton("−")
        minus.setObjectName("BarStep")
        minus.setFixedSize(34, 28)
        minus.setCursor(Qt.CursorShape.PointingHandCursor)
        minus.clicked.connect(lambda: self.decreased.emit(item.id))

        plus = QPushButton("+")
        plus.setObjectName("BarStep")
        plus.setFixedSize(34, 28)
        plus.setCursor(Qt.CursorShape.PointingHandCursor)
        plus.clicked.connect(lambda: self.increased.emit(item.id))

        self.qty_input = NumberInput(qty, 26)
        self.qty_input.setObjectName("QtyEdit")
        self.qty_input.setCursor(Qt.CursorShape.IBeamCursor)
        self.qty_input.setToolTip("Введите количество и нажмите Enter")
        self.qty_input.valueChanged.connect(self._on_qty_text)
        self.qty_input.editingFinished.connect(self._on_qty_finished)
        bar.addWidget(minus)
        bar.addWidget(self.qty_input, 1, Qt.AlignmentFlag.AlignVCenter)
        bar.addWidget(plus)

    def _on_qty_text(self, value: int) -> None:
        if value > 0:
            self._last_qty = value
        self.qtyEdited.emit(self.item.id, value)

    def _on_qty_finished(self) -> None:
        if not self.qty_input.text().strip():
            self.qty_input.set_value(self._last_qty)
            self.qtyCommitted.emit(self.item.id, self._last_qty)
            return
        self.qtyCommitted.emit(self.item.id, self.qty_input.value())

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt naming
        if event.button() == Qt.MouseButton.LeftButton:
            self.chosen.emit(self.item.id)
        super().mousePressEvent(event)


# --------------------------------------------------------------------- pages


class BuyoutPage(QWidget):
    def __init__(self, app) -> None:
        super().__init__()
        self.app = app
        self.service = app.service
        self.cards: dict[int, GoodsCard] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 16)
        root.setSpacing(12)

        self.host = OverlayHost()
        host_layout = self.host.layout()
        host_layout.setSpacing(10)

        title_row = QWidget()
        title_row.setFixedHeight(24)
        title_layout = QHBoxLayout(title_row)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.addWidget(section_title("ТОВАРЫ НА СКУП"))
        title_layout.addStretch(1)
        host_layout.addWidget(title_row)

        content = QWidget()
        self.grid = QGridLayout(content)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(12)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop)
        for column in range(5):
            self.grid.setColumnStretch(column, 1)
        host_layout.addWidget(_scrollable(content), 1)
        root.addWidget(self.host, 1)

        self.picker = ItemPicker(
            columns=8,
            row_height=120,
            searchable=True,
            close_height=34,
        )
        self.picker.itemChosen.connect(self._add_good)
        self.picker.searchChanged.connect(self._filter_picker)
        self.host.set_overlay(self.picker)

        root.addWidget(self._build_footer())
        self.rebuild()

    # ---------------------------------------------------------------- footer

    def _build_footer(self) -> QFrame:
        footer = QFrame()
        footer.setObjectName("Footer")
        footer.setFixedHeight(112)
        layout = QHBoxLayout(footer)
        layout.setContentsMargins(20, 14, 20, 14)
        layout.setSpacing(10)

        totals = QVBoxLayout()
        totals.setSpacing(0)
        totals.addWidget(section_title("ИТОГОВАЯ СУММА"))
        self.total_label = label("0", 36, GREEN, 800)
        totals.addWidget(self.total_label)
        self.count_label = label("Всего штук: 0", 12, MUTED)
        totals.addWidget(self.count_label)
        layout.addLayout(totals)
        layout.addStretch(1)

        reset = ghost_button("Сбросить кол-во", 42, 150)
        reset.clicked.connect(self.reset_qty)
        self.copy_button = accent_button("Копировать", 42, 160)
        self.copy_button.clicked.connect(self.copy)
        layout.addWidget(reset)
        layout.addWidget(self.copy_button)
        return footer

    # ------------------------------------------------------------------ grid

    def rebuild(self) -> None:
        clear_layout(self.grid)
        self.cards.clear()
        view = self.service.buyout_view()
        for index, row in enumerate(view["cards"]):
            card = GoodsCard(
                self.service.catalog[row["id"]],
                row["price"],
                row["qty"],
                row["sum_text"],
            )
            card.priceEdited.connect(self._on_price)
            card.qtyEdited.connect(self._on_qty)
            card.deleted.connect(self._on_delete)
            self.cards[row["id"]] = card
            self.grid.addWidget(card, index // 5, index % 5)

        add = add_tile(320)
        add.clicked.connect(self._open_picker)
        position = len(view["cards"])
        self.grid.addWidget(add, position // 5, position % 5)
        self._apply_totals(view)

    def refresh_totals(self) -> None:
        self._apply_totals(self.service.buyout_view())

    def _apply_totals(self, view: dict) -> None:
        self.total_label.setText(view["total_text"])
        self.count_label.setText(view["count_text"])
        self.copy_button.setText(view["copy_text"])

    def refresh_prices(self) -> None:
        view = self.service.buyout_view()
        for row in view["cards"]:
            if row["custom_price"]:
                continue
            card = self.cards.get(row["id"])
            if card is not None:
                card.set_price(row["price"])
                card.set_sum_text(row["sum_text"])
        self._apply_totals(view)

    # --------------------------------------------------------------- actions

    def _open_picker(self) -> None:
        self._filter_picker("")
        self.picker.clear_search()
        self.host.show_overlay()
        if self.picker.search is not None:
            self.picker.search.setFocus()

    def _filter_picker(self, text: str) -> None:
        entries = [
            (row["id"], row["name"], row["icon"], row["color"])
            for row in self.service.picker_view("goods", text)
        ]
        self.picker.set_items(entries)

    def _add_good(self, item_id: int) -> None:
        self.service.add_good(item_id)
        self.host.hide_overlay()
        self.picker.clear_search()
        self.rebuild()

    def _on_delete(self, item_id: int) -> None:
        self.service.remove_good(item_id)
        self.rebuild()

    def _on_price(self, item_id: int, value: int) -> None:
        self.service.set_good_price(item_id, value)
        self._sync_row(item_id)

    def _on_qty(self, item_id: int, value: int) -> None:
        self.service.set_good_qty(item_id, value)
        self._sync_row(item_id)

    def _sync_row(self, item_id: int) -> None:
        view = self.service.buyout_view()
        for row in view["cards"]:
            if row["id"] == item_id:
                card = self.cards.get(item_id)
                if card is not None:
                    card.set_price(row["price"])
                    card.set_qty(row["qty"])
                    card.set_sum_text(row["sum_text"])
                break
        self._apply_totals(view)
        self._copied_reset()

    def reset_qty(self) -> None:
        self.service.reset_goods_qty()
        view = self.service.buyout_view()
        for row in view["cards"]:
            card = self.cards.get(row["id"])
            if card is not None:
                card.set_qty(row["qty"])
                card.set_sum_text(row["sum_text"])
        self._apply_totals(view)
        self._copied_reset()

    def _copied_reset(self) -> None:
        self.service.set_buy_copied(False)
        self.copy_button.setText("Копировать")

    def copy(self) -> None:
        view = self.service.buyout_view()
        QGuiApplication.clipboard().setText(view["copy_payload"])
        self.service.set_buy_copied(True)
        self.copy_button.setText("Скопировано")


class PricesPage(QWidget):
    def __init__(self, app) -> None:
        super().__init__()
        self.app = app
        self.service = app.service
        self.cards: dict[int, PricesCard] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 16)
        root.setSpacing(12)

        header = QHBoxLayout()
        header.setSpacing(10)
        header.addWidget(section_title("ЦЕНЫ"))
        header.addStretch(1)
        header.addWidget(label("Энергия:", 12, MUTED))
        self.energy_qty_input = NumberInput(self.service.energy_qty, 34)
        self.energy_qty_input.setFixedWidth(60)
        self.energy_qty_input.valueChanged.connect(self._on_energy_qty)
        self.energy_qty_input.editingFinished.connect(self._finish_energy_qty)
        header.addWidget(self.energy_qty_input)
        header.addWidget(label("батарей за", 11, MUTED))
        self.energy_price_input = NumberInput(
            self.service.energy_stack_price(), 34
        )
        self.energy_price_input.setFixedWidth(90)
        self.energy_price_input.valueChanged.connect(self._on_energy_price)
        self.energy_price_input.editingFinished.connect(self._finish_energy_price)
        header.addWidget(self.energy_price_input)
        self.energy_unit_label = label("", 11, MUTED_2, 600)
        header.addWidget(self.energy_unit_label)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Поиск предмета…")
        self.search.setFixedSize(260, 34)
        self.search.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.search.setStyleSheet("QLineEdit { background: #16181e; }")
        self.search.textChanged.connect(self._filter)
        header.addWidget(self.search)

        reset = ghost_button("Сбросить цены", 34)
        reset.clicked.connect(self.reset)
        header.addWidget(reset)
        root.addLayout(header)

        content = QWidget()
        self.grid = QGridLayout(content)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(12)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop)
        for column in range(6):
            self.grid.setColumnStretch(column, 1)

        for row in self.service.prices_view()["cards"]:
            card = PricesCard(
                self.service.catalog[row["id"]],
                row["stack_price"],
                row["stack_qty"],
                row["unit_price_text"],
                parent=content,
            )
            card.priceEdited.connect(self._on_price)
            card.stackQtyEdited.connect(self._on_stack_qty)
            self.cards[row["id"]] = card

        self._apply_energy(self.service.prices_view()["energy"])
        self._arrange("")
        root.addWidget(_scrollable(content), 1)

    def _arrange(self, query: str) -> None:
        visible = [
            row["id"]
            for row in self.service.prices_view(query)["cards"]
            if row["visible"]
        ]
        for card in self.cards.values():
            self.grid.removeWidget(card)
            card.hide()
        for index, item_id in enumerate(visible):
            card = self.cards[item_id]
            self.grid.addWidget(card, index // 6, index % 6)
            card.show()

    def _filter(self, text: str) -> None:
        self._arrange(text.strip().lower())

    def refresh_prices(self) -> None:
        view = self.service.prices_view()
        for row in view["cards"]:
            card = self.cards.get(row["id"])
            if card is not None:
                card.set_values(
                    row["stack_price"],
                    row["stack_qty"],
                    row["unit_price_text"],
                )
        self._apply_energy(view["energy"])

    def _apply_energy(self, energy: dict) -> None:
        if self.energy_qty_input.value() != energy["qty"] and not (
            self.energy_qty_input.hasFocus()
            and not self.energy_qty_input.text().strip()
        ):
            self.energy_qty_input.set_value(energy["qty"])
        if self.energy_price_input.value() != energy["stack_price"] and not (
            self.energy_price_input.hasFocus()
            and not self.energy_price_input.text().strip()
        ):
            self.energy_price_input.set_value(energy["stack_price"])
        self.energy_unit_label.setText(energy["unit_text"])
        hint = energy["hint"]
        for widget in (
            self.energy_qty_input,
            self.energy_price_input,
            self.energy_unit_label,
        ):
            widget.setToolTip(hint)

    def _sync_card(self, item_id: int) -> None:
        for row in self.service.prices_view()["cards"]:
            if row["id"] == item_id:
                card = self.cards.get(item_id)
                if card is not None:
                    card.set_values(
                        row["stack_price"],
                        row["stack_qty"],
                        row["unit_price_text"],
                    )
                break

    def _sync_energy(self) -> None:
        self._apply_energy(self.service.prices_view()["energy"])

    def _finish_energy_qty(self) -> None:
        if self.energy_qty_input.text().strip():
            return
        self.service.set_energy_stack_qty(0)
        self.energy_qty_input.set_value(self.service.energy_qty)
        self._sync_energy()
        self.app.price_changed()

    def _finish_energy_price(self) -> None:
        if self.energy_price_input.text().strip():
            return
        self.service.set_energy_stack_price(0)
        self.energy_price_input.set_value(self.service.energy_stack_price())
        self._sync_energy()
        self.app.price_changed()

    def _on_price(self, item_id: int, value: int) -> None:
        self.service.set_item_stack_price(item_id, value)
        self._sync_card(item_id)
        self.app.price_changed()

    def _on_stack_qty(self, item_id: int, value: int) -> None:
        self.service.set_item_stack_qty(item_id, value)
        self._sync_card(item_id)
        self.app.price_changed()

    def _on_energy_price(self, value: int) -> None:
        self.service.set_energy_stack_price(value)
        self._sync_energy()
        self.app.price_changed()

    def _on_energy_qty(self, value: int) -> None:
        self.service.set_energy_stack_qty(value)
        self._sync_energy()
        self.app.price_changed()

    def reset(self) -> None:
        self.service.reset_prices()
        self.refresh_prices()
        self.app.price_changed()


class ProfitPage(QWidget):
    def __init__(self, app) -> None:
        super().__init__()
        self.app = app
        self.service = app.service
        self.rows: dict[int, ProfitRow] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 16)
        root.setSpacing(12)

        self.host = OverlayHost()
        host_layout = self.host.layout()
        host_layout.setSpacing(10)

        content = QWidget()
        self.list_layout = QVBoxLayout(content)
        self.list_layout.setContentsMargins(0, 0, 0, 0)
        self.list_layout.setSpacing(10)
        self.list_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        host_layout.addWidget(_scrollable(content), 1)
        root.addWidget(self.host, 1)

        self.picker = ItemPicker(
            columns=8,
            row_height=120,
            searchable=True,
            close_height=34,
        )
        self.picker.itemChosen.connect(self._add_item)
        self.picker.searchChanged.connect(self._filter_picker)
        self.host.set_overlay(self.picker)

        root.addWidget(self._build_footer())
        self.rebuild()

    # ---------------------------------------------------------------- footer

    def _build_footer(self) -> QFrame:
        footer = QFrame()
        footer.setObjectName("Footer")
        footer.setFixedHeight(96)
        layout = QHBoxLayout(footer)
        layout.setContentsMargins(20, 14, 20, 14)
        layout.setSpacing(10)

        layout.addWidget(
            label(
                "НАЧАЛЬНАЯ\nСУММА",
                11,
                MUTED,
                700,
                Qt.AlignmentFlag.AlignVCenter,
            )
        )
        self.initial_input = GroupedNumberInput(self.service.initial_balance, 42)
        self.initial_input.setFixedWidth(150)
        self.initial_input.valueChanged.connect(self._on_initial)
        layout.addWidget(self.initial_input)

        layout.addSpacing(24)
        layout.addWidget(section_title("ИТОГО"))
        self.total_input = QLineEdit("0")
        self.total_input.setReadOnly(True)
        self.total_input.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.total_input.setFixedSize(160, 42)
        self.total_input.setFont(font(16, 700))
        self.total_input.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        layout.addWidget(self.total_input)

        layout.addStretch(1)
        layout.addWidget(section_title("ЧИСТЫЙ ПРОФИТ"))
        self.profit_input = QLineEdit("0")
        self.profit_input.setReadOnly(True)
        self.profit_input.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.profit_input.setFixedSize(150, 42)
        self.profit_input.setFont(font(16, 700))
        self.profit_input.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        layout.addWidget(self.profit_input)
        return footer

    # ------------------------------------------------------------------ rows

    def rebuild(self) -> None:
        clear_layout(self.list_layout)
        self.rows.clear()
        view = self.service.profit_view()
        for row in view["rows"]:
            widget = ProfitRow(
                self.service.catalog[row["id"]],
                row["price"],
                row["qty"],
                row["total_text"],
            )
            widget.priceEdited.connect(self._on_price)
            widget.qtyEdited.connect(self._on_qty)
            widget.deleted.connect(self._on_delete)
            self.rows[row["id"]] = widget
            self.list_layout.addWidget(widget)
        self.list_layout.addWidget(self._build_add_button())
        self._apply_totals(view)

    def _build_add_button(self) -> QPushButton:
        button = QPushButton()
        button.setObjectName("AddTile")
        button.setFixedHeight(72)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        layout = QHBoxLayout(button)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon = QLabel()
        icon.setPixmap(icon_pixmap("plus", ACCENT, 28, stroke=2.0))
        layout.addWidget(icon)
        layout.addWidget(label("Добавить товар", 14, MUTED_2, 600))
        button.clicked.connect(self._open_picker)
        return button

    def refresh_all(self) -> None:
        view = self.service.profit_view()
        for row in view["rows"]:
            widget = self.rows.get(row["id"])
            if widget is not None:
                widget.set_values(row["price"], row["qty"], row["total_text"])
        self._apply_totals(view)

    def refresh_prices(self) -> None:
        self.refresh_all()

    def _apply_totals(self, view: dict) -> None:
        self.total_input.setText(view["total_text"])
        self.profit_input.setText(view["profit_text"])
        self.profit_input.setStyleSheet(
            f"color: {GREEN if view['profit_positive'] else RED};"
        )

    # --------------------------------------------------------------- actions

    def _open_picker(self) -> None:
        self._filter_picker("")
        self.picker.clear_search()
        self.host.show_overlay()
        if self.picker.search is not None:
            self.picker.search.setFocus()

    def _filter_picker(self, text: str) -> None:
        entries = [
            (row["id"], row["name"], row["icon"], row["color"])
            for row in self.service.picker_view("sales", text)
        ]
        self.picker.set_items(entries)

    def _add_item(self, item_id: int) -> None:
        self.service.add_sale(item_id)
        self.host.hide_overlay()
        self.picker.clear_search()
        self.rebuild()

    def _on_delete(self, item_id: int) -> None:
        self.service.remove_sale(item_id)
        self.rebuild()

    def _on_price(self, item_id: int, value: int) -> None:
        self.service.set_sale_price(item_id, value)
        self._sync_row(item_id)

    def _on_qty(self, item_id: int, value: int) -> None:
        self.service.set_sale_qty(item_id, value)
        self._sync_row(item_id)

    def _on_initial(self, value: int) -> None:
        self.service.set_initial_balance(value)
        self._apply_totals(self.service.profit_view())

    def _sync_row(self, item_id: int) -> None:
        view = self.service.profit_view()
        for row in view["rows"]:
            if row["id"] == item_id:
                widget = self.rows.get(item_id)
                if widget is not None:
                    widget.set_values(row["price"], row["qty"], row["total_text"])
                break
        self._apply_totals(view)


class CraftPage(QWidget):
    def __init__(self, app) -> None:
        super().__init__()
        self.app = app
        self.service = app.service

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 16)
        root.setSpacing(12)

        top = QHBoxLayout()
        top.setSpacing(16)

        self.left = OverlayHost()
        self.left.setFixedWidth(632)
        left_layout = self.left.layout()
        left_layout.setSpacing(10)

        title_row = QWidget()
        title_row.setFixedHeight(24)
        title_layout = QHBoxLayout(title_row)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.addWidget(section_title("МОИ КРАФТЫ"))
        title_layout.addStretch(1)
        left_layout.addWidget(title_row)

        content = QWidget()
        self.tiles_grid = QGridLayout(content)
        self.tiles_grid.setContentsMargins(0, 0, 0, 0)
        self.tiles_grid.setSpacing(12)
        self.tiles_grid.setAlignment(
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
        )
        left_layout.addWidget(_scrollable(content, hide_bar=True), 1)
        top.addWidget(self.left)

        self.picker = ItemPicker(
            columns=4, row_height=110, searchable=True, icon_stroke=1.5
        )
        self.picker.itemChosen.connect(self._add_craft)
        self.picker.searchChanged.connect(self._filter_picker)
        self.left.set_overlay(self.picker)

        self.right_stack = QStackedWidget()

        placeholder = QFrame()
        placeholder.setObjectName("Panel")
        placeholder_layout = QVBoxLayout(placeholder)
        placeholder_layout.addWidget(
            label(
                "Добавьте предмет, чтобы увидеть граф крафта",
                14,
                MUTED,
                400,
                Qt.AlignmentFlag.AlignCenter,
            )
        )
        self.right_stack.addWidget(placeholder)
        self.right_stack.addWidget(self._build_graph_panel())
        top.addWidget(self.right_stack, 1)
        root.addLayout(top, 1)

        root.addWidget(self._build_footer())
        self.refresh_all()

    # ------------------------------------------------------------- graph panel

    def _build_graph_panel(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("Panel")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(23, 14, 23, 14)
        layout.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(12)
        left = QVBoxLayout()
        left.setSpacing(2)
        left.addWidget(section_title("ГРАФ КРАФТА"))
        self.name_label = label("", 20, TEXT, 700)
        left.addWidget(self.name_label)
        header.addLayout(left)
        header.addStretch(1)

        right = QVBoxLayout()
        right.setSpacing(0)
        self.cost_label = label("0", 20, GREEN, 700, Qt.AlignmentFlag.AlignRight)
        right.addWidget(self.cost_label)
        self.unit_label = label("за 1 шт: 0", 12, MUTED, 400, Qt.AlignmentFlag.AlignRight)
        right.addWidget(self.unit_label)
        self.energy_label = label("", 11, MUTED, 400, Qt.AlignmentFlag.AlignRight)
        self.energy_label.hide()
        right.addWidget(self.energy_label)
        header.addLayout(right)
        header.setAlignment(left, Qt.AlignmentFlag.AlignBottom)
        header.setAlignment(right, Qt.AlignmentFlag.AlignBottom)
        layout.addLayout(header)

        layout.addWidget(
            label(
                "Перетаскивайте узлы. Клик по узлу с жёлтым кольцом: крафтить или купить",
                12,
                MUTED,
            )
        )

        self.graph = GraphView(self.app.graph_pos)
        self.graph.toggled.connect(self._toggle_node)
        layout.addWidget(self.graph)
        layout.addStretch(1)
        return panel

    # -------------------------------------------------------------- left grid

    def _render_tiles(self, view: dict) -> None:
        clear_layout(self.tiles_grid)
        tiles = view["tiles"]
        for index, row in enumerate(tiles):
            tile = CraftTile(
                self.service.catalog[row["id"]],
                row["qty"],
                active=row["active"],
            )
            tile.chosen.connect(self._select)
            tile.removed.connect(self._remove)
            tile.increased.connect(self._increase)
            tile.decreased.connect(self._decrease)
            tile.qtyEdited.connect(self._edit_qty)
            tile.qtyCommitted.connect(self._commit_qty)
            self.tiles_grid.addWidget(tile, index // 4, index % 4)

        add = add_tile(149, icon_size=52, text_size=14, width=149)
        add.clicked.connect(self._open_picker)
        position = len(tiles)
        self.tiles_grid.addWidget(add, position // 4, position % 4)

    def _select(self, item_id: int) -> None:
        self.service.select_craft(item_id)
        self.refresh_all()

    def _remove(self, item_id: int) -> None:
        self.service.remove_craft(item_id)
        self.refresh_all()

    def _increase(self, item_id: int) -> None:
        self.service.step_craft(item_id, 1)
        self.refresh_all()

    def _decrease(self, item_id: int) -> None:
        self.service.step_craft(item_id, -1)
        self.refresh_all()

    def _edit_qty(self, item_id: int, qty: int) -> None:
        if qty <= 0:
            return
        self.service.set_craft_qty(item_id, qty)
        self.refresh_money()

    def _commit_qty(self, item_id: int, qty: int) -> None:
        self.service.set_craft_qty(item_id, qty)
        self.refresh_all()

    def _open_picker(self) -> None:
        self._filter_picker("")
        self.picker.clear_search()
        self.left.show_overlay()
        if self.picker.search is not None:
            self.picker.search.setFocus()

    def _filter_picker(self, text: str) -> None:
        entries = [
            (row["id"], row["name"], row["icon"], row["color"])
            for row in self.service.picker_view("crafts", text)
        ]
        self.picker.set_items(entries)

    def _add_craft(self, item_id: int) -> None:
        self.service.add_craft(item_id)
        self.left.hide_overlay()
        self.picker.clear_search()
        self.refresh_all()

    # ----------------------------------------------------------------- graph

    def _toggle_node(self, item_id: int) -> None:
        self.service.toggle_buy(item_id)
        self.refresh_all()

    # ---------------------------------------------------------------- footer

    def _build_footer(self) -> QFrame:
        footer = QFrame()
        footer.setObjectName("Footer")
        footer.setFixedHeight(132)
        layout = QHBoxLayout(footer)
        layout.setContentsMargins(20, 14, 20, 14)
        layout.setSpacing(24)

        totals = QWidget()
        totals.setFixedWidth(230)
        totals_layout = QVBoxLayout(totals)
        totals_layout.setContentsMargins(0, 0, 0, 0)
        totals_layout.setSpacing(0)
        totals_layout.addWidget(section_title("ИТОГОВАЯ СЕБЕСТОИМОСТЬ"))
        self.total_label = label("0", 36, GREEN, 800)
        totals_layout.addWidget(self.total_label)
        self.total_name = label("предмет не выбран", 12, MUTED)
        totals_layout.addWidget(self.total_name)
        layout.addWidget(totals)

        shopping = QWidget()
        shopping_layout = QVBoxLayout(shopping)
        shopping_layout.setContentsMargins(0, 0, 0, 0)
        shopping_layout.setSpacing(6)
        shopping_layout.addWidget(label("Нужно купить", 12, MUTED))

        self.chips_widget = QWidget()
        self.chips_widget.setStyleSheet("background: transparent;")
        self.chips_layout = FlowLayout(self.chips_widget, 6)
        scroll = _scrollable(self.chips_widget)
        scroll.setWidgetResizable(True)
        shopping_layout.addWidget(scroll, 1)
        layout.addWidget(shopping, 1)

        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        reset = ghost_button("Сбросить", 42, 120)
        reset.clicked.connect(self.reset)
        self.copy_button = accent_button("Копировать", 42, 150)
        self.copy_button.clicked.connect(self.copy)
        buttons.addWidget(reset)
        buttons.addWidget(self.copy_button)
        layout.addLayout(buttons)
        return footer

    def refresh_all(self) -> None:
        view = self.service.craft_view()
        self._render_tiles(view)
        self._render_panel(view)
        self._render_footer(view)
        self.copy_button.setText(view["copy_text"])

    def refresh_money(self) -> None:
        view = self.service.craft_view()
        self._render_panel(view)
        self._render_footer(view)
        self.copy_button.setText(view["copy_text"])

    def _render_panel(self, view: dict) -> None:
        panel = view["panel"]
        if panel is None:
            self.right_stack.setCurrentIndex(0)
            return
        self.right_stack.setCurrentIndex(1)
        self.name_label.setText(panel["name"])
        self.cost_label.setText(panel["cost_text"])
        self.unit_label.setText(panel["unit_text"])
        self.energy_label.setText(panel["energy_text"])
        self.energy_label.setVisible(bool(panel["energy_text"]))
        self.graph.set_graph(panel["graph"])

    def _render_footer(self, view: dict) -> None:
        footer = view["footer"]
        self.total_label.setText(footer["total_text"])
        self.total_name.setText(footer["name_text"])
        clear_layout(self.chips_layout)
        for chip_data in footer["chips"]:
            chip = QLabel(
                f"{chip_data['name']} <b>×{chip_data['qty']}</b> "
                f'<span style="color:{MUTED}">{chip_data["sum_text"]}</span>'
            )
            chip.setTextFormat(Qt.TextFormat.RichText)
            chip.setFont(font(12))
            chip.setStyleSheet(
                "background: #111318; border: 1px solid #2c313c; "
                "border-radius: 7px; padding: 4px 9px;"
            )
            chip.adjustSize()
            self.chips_layout.addWidget(chip)

    def reset(self) -> None:
        self.service.reset_crafts()
        self.refresh_all()

    def copy(self) -> None:
        view = self.service.craft_view()
        if not view["copy_payload"]:
            return
        QGuiApplication.clipboard().setText(view["copy_payload"])
        self.service.set_craft_copied(True)
        self.copy_button.setText("Скопировано")
