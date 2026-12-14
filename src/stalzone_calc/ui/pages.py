"""The three application pages: buyout, craft and prices."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..core.calculator import build_graph, fmt, plan
from ..core.models import Item
from .graph import GraphView
from .icons import icon_pixmap
from .theme import (
    GREEN,
    MUTED,
    TEXT,
    font,
    label,
    section_title,
)
from .widgets import (
    Card,
    FlowLayout,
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


@dataclass
class Good:
    """Buyout row: quantity and an optional per-row price override."""

    qty: int = 0
    price: int | None = None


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

    def __init__(self, item: Item, price: int, qty: int) -> None:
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
        self.sum_label = label(fmt(price * qty), 14, item.color, 700)
        sums.addWidget(self.sum_label)
        layout.addLayout(sums)

        self.close_button = flat_button("×", 28, 28, 18)
        self.close_button.move(0, 8)
        self.close_button.clicked.connect(lambda: self.deleted.emit(item.id))
        self.close_button.raise_()

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().resizeEvent(event)
        self.close_button.move(self.width() - 34, 8)

    def set_price(self, price: int) -> None:
        self._price = price
        self.price_input.set_value(price)
        self.set_sum(self._price * self._qty)

    def set_qty(self, qty: int) -> None:
        self._qty = qty
        self.qty_input.set_value(qty)
        self.set_sum(self._price * self._qty)

    def set_sum(self, value: float) -> None:
        self.sum_label.setText(fmt(value))

    def _increase(self) -> None:
        self.qty_input.set_value(self.qty_input.value() + 1)

    def _decrease(self) -> None:
        self.qty_input.set_value(max(0, self.qty_input.value() - 1))


class PricesCard(Card):
    priceEdited = Signal(int, int)

    def __init__(self, item: Item, price: int, custom: bool) -> None:
        super().__init__()
        self.item = item
        self.set_border_custom(custom)
        self.setFixedHeight(158)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        icon = QLabel()
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setPixmap(icon_pixmap(item.icon, item.color, 46))
        layout.addWidget(icon, 0, Qt.AlignmentFlag.AlignHCenter)

        name = label(item.name, 13, TEXT, 600, Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(name)

        self.price_input = NumberInput(price)
        self.price_input.valueChanged.connect(
            lambda value: self.priceEdited.emit(item.id, value)
        )
        layout.addWidget(self.price_input)

    def set_price(self, price: int) -> None:
        self.price_input.set_value(price)


class CraftTile(Card):
    chosen = Signal(int)
    removed = Signal(int)
    increased = Signal(int)
    decreased = Signal(int)

    def __init__(self, item: Item, qty: int, active: bool = False) -> None:
        super().__init__(accent=item.color, active=active, accent_inset=14)
        self.item = item
        self.setFixedSize(149, 149)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self.remove_button = flat_button("×", 28, 28, 18)
        self.remove_button.setParent(self)
        self.remove_button.move(117, 4)
        self.remove_button.clicked.connect(lambda: self.removed.emit(item.id))
        self.remove_button.raise_()

        self.icon_label = QLabel(self)
        self.icon_label.setGeometry(0, 24, 149, 56)
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.icon_label.setPixmap(icon_pixmap(item.icon, item.color, 50))

        self.name_label = label(item.name, 13, TEXT, 600, Qt.AlignmentFlag.AlignCenter)
        self.name_label.setParent(self)
        self.name_label.setGeometry(0, 82, 149, 20)

        self.qty_bar = QWidget(self)
        self.qty_bar.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.qty_bar.setGeometry(8, 111, 133, 30)
        self.qty_bar.setStyleSheet(
            "background: #111318; border: 1px solid #2c313c; border-radius: 8px;"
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

        self.qty_label = label(str(qty), 14, TEXT, 700, Qt.AlignmentFlag.AlignCenter)
        bar.addWidget(minus)
        bar.addWidget(self.qty_label, 1)
        bar.addWidget(plus)

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt naming
        if event.button() == Qt.MouseButton.LeftButton:
            self.chosen.emit(self.item.id)
        super().mousePressEvent(event)


# --------------------------------------------------------------------- pages


class BuyoutPage(QWidget):
    def __init__(self, app) -> None:
        super().__init__()
        self.app = app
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
            columns=8, row_height=120, title="Выберите товар", close_height=34
        )
        self.picker.itemChosen.connect(self._add_good)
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
        for index, item_id in enumerate(self.app.goods):
            good = self.app.goods[item_id]
            card = GoodsCard(
                self.app.catalog[item_id],
                self.app.good_price(item_id),
                good.qty,
            )
            card.priceEdited.connect(self._on_price)
            card.qtyEdited.connect(self._on_qty)
            card.deleted.connect(self._on_delete)
            self.cards[item_id] = card
            self.grid.addWidget(card, index // 5, index % 5)

        add = add_tile(320)
        add.clicked.connect(self._open_picker)
        position = len(self.app.goods)
        self.grid.addWidget(add, position // 5, position % 5)
        self.refresh_totals()

    def refresh_totals(self) -> None:
        total = 0
        count = 0
        for item_id, good in self.app.goods.items():
            total += self.app.good_price(item_id) * good.qty
            count += good.qty
        self.total_label.setText(fmt(total))
        self.count_label.setText(f"Всего штук: {count}")

    def refresh_prices(self) -> None:
        for item_id, card in self.cards.items():
            if self.app.goods[item_id].price is None:
                card.set_price(self.app.prices[item_id])
        self.refresh_totals()

    # --------------------------------------------------------------- actions

    def _open_picker(self) -> None:
        entries = [
            (
                item_id,
                self.app.catalog[item_id].name,
                self.app.catalog[item_id].icon,
                self.app.catalog[item_id].color,
            )
            for item_id in self.app.catalog.order
            if item_id not in self.app.goods
        ]
        self.picker.set_items(entries)
        self.host.show_overlay()

    def _add_good(self, item_id: int) -> None:
        self.app.add_good(item_id)
        self.host.hide_overlay()
        self.rebuild()

    def _on_delete(self, item_id: int) -> None:
        self.app.remove_good(item_id)
        self.rebuild()

    def _on_price(self, item_id: int, value: int) -> None:
        self.app.set_good_price(item_id, value)
        card = self.cards.get(item_id)
        if card is not None:
            card.set_sum(value * self.app.goods[item_id].qty)
        self.refresh_totals()
        self._copied_reset()

    def _on_qty(self, item_id: int, value: int) -> None:
        self.app.set_good_qty(item_id, value)
        card = self.cards.get(item_id)
        if card is not None:
            card.set_sum(self.app.good_price(item_id) * value)
        self.refresh_totals()
        self._copied_reset()

    def reset_qty(self) -> None:
        self.app.reset_goods_qty()
        for card in self.cards.values():
            card.set_qty(0)
        self.refresh_totals()
        self._copied_reset()

    def _copied_reset(self) -> None:
        self.app.buy_copied = False
        self.copy_button.setText("Копировать")

    def copy(self) -> None:
        rows: list[str] = []
        total = 0
        for item_id, good in self.app.goods.items():
            if not good.qty:
                continue
            item = self.app.catalog[item_id]
            price = self.app.good_price(item_id)
            total += price * good.qty
            rows.append(
                f"{item.name} ×{good.qty} по {fmt(price)} = {fmt(price * good.qty)}"
            )
        rows.append(f"Итого: {fmt(total)}")
        QGuiApplication.clipboard().setText("\n".join(rows))
        self.app.buy_copied = True
        self.copy_button.setText("Скопировано")


class PricesPage(QWidget):
    def __init__(self, app) -> None:
        super().__init__()
        self.app = app
        self.cards: dict[int, PricesCard] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 16)
        root.setSpacing(12)

        header = QHBoxLayout()
        header.setSpacing(10)
        header.addWidget(section_title("ЦЕНЫ ЗА 1 ШТ."))
        header.addStretch(1)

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

        for item_id in self.app.catalog.order:
            item = self.app.catalog[item_id]
            card = PricesCard(
                item,
                int(self.app.prices[item_id]),
                self.app.prices[item_id] != self.app.defaults[item_id],
            )
            card.priceEdited.connect(self._on_price)
            self.cards[item_id] = card

        self._arrange("")
        root.addWidget(_scrollable(content), 1)

    def _arrange(self, query: str) -> None:
        visible = [
            item_id
            for item_id in self.app.catalog.order
            if query in self.app.catalog[item_id].name.lower()
        ]
        for card in self.cards.values():
            self.grid.removeWidget(card)
            card.hide()
        for index, item_id in enumerate(visible):
            card = self.cards[item_id]
            card.show()
            self.grid.addWidget(card, index // 6, index % 6)

    def _filter(self, text: str) -> None:
        self._arrange(text.strip().lower())

    def refresh_prices(self) -> None:
        for item_id, card in self.cards.items():
            price = int(self.app.prices[item_id])
            card.set_price(price)
            card.set_border_custom(price != self.app.defaults[item_id])

    def _on_price(self, item_id: int, value: int) -> None:
        self.app.set_price(item_id, value)
        card = self.cards.get(item_id)
        if card is not None:
            card.set_border_custom(value != self.app.defaults[item_id])
        self.app.price_changed()

    def reset(self) -> None:
        self.app.reset_prices()
        self.refresh_prices()
        self.app.price_changed()


class CraftPage(QWidget):
    def __init__(self, app) -> None:
        super().__init__()
        self.app = app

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

    def rebuild_tiles(self) -> None:
        clear_layout(self.tiles_grid)
        added = [
            item_id
            for item_id in self.app.catalog.order
            if self.app.craft_qty.get(item_id, 0) > 0
            and self.app.catalog[item_id].craftable
        ]
        selected = self.app.selected_id()
        for index, item_id in enumerate(added):
            tile = CraftTile(
                self.app.catalog[item_id],
                self.app.craft_qty[item_id],
                active=item_id == selected,
            )
            tile.chosen.connect(self._select)
            tile.removed.connect(self._remove)
            tile.increased.connect(self._increase)
            tile.decreased.connect(self._decrease)
            self.tiles_grid.addWidget(tile, index // 4, index % 4)

        add = add_tile(149, icon_size=52, text_size=14, width=149)
        add.clicked.connect(self._open_picker)
        position = len(added)
        self.tiles_grid.addWidget(add, position // 4, position % 4)

    def _select(self, item_id: int) -> None:
        self.app.select_craft(item_id)
        self.rebuild_tiles()
        self.refresh_panel()
        self.refresh_footer()

    def _remove(self, item_id: int) -> None:
        self.app.remove_craft(item_id)
        self.refresh_all()

    def _step(self, item_id: int) -> int:
        output = self.app.catalog[item_id].output_qty
        return output if output > 1 else 1

    def _increase(self, item_id: int) -> None:
        step = self._step(item_id)
        self.app.set_craft_qty(item_id, self.app.craft_qty.get(item_id, 0) + step)
        self.refresh_all()

    def _decrease(self, item_id: int) -> None:
        step = self._step(item_id)
        self.app.set_craft_qty(
            item_id, max(0, self.app.craft_qty.get(item_id, 0) - step)
        )
        self.refresh_all()

    def _open_picker(self) -> None:
        self._filter_picker("")
        self.picker.clear_search()
        self.left.show_overlay()
        if self.picker.search is not None:
            self.picker.search.setFocus()

    def _filter_picker(self, text: str) -> None:
        query = text.strip().lower()
        entries = [
            (
                item_id,
                self.app.catalog[item_id].name,
                self.app.catalog[item_id].icon,
                self.app.catalog[item_id].color,
            )
            for item_id in self.app.catalog.craftable_ids()
            if self.app.craft_qty.get(item_id, 0) <= 0
            and query in self.app.catalog[item_id].name.lower()
        ]
        self.picker.set_items(entries)

    def _add_craft(self, item_id: int) -> None:
        step = self._step(item_id)
        self.app.set_craft_qty(item_id, step)
        self.left.hide_overlay()
        self.picker.clear_search()
        self.refresh_all()

    # ----------------------------------------------------------------- graph

    def _toggle_node(self, item_id: int) -> None:
        self.app.toggle_buy(item_id)
        self.refresh_panel()
        self.refresh_footer()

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
        self.rebuild_tiles()
        self.refresh_panel()
        self.refresh_footer()
        self.copy_button.setText(
            "Скопировано" if self.app.copied else "Копировать"
        )

    def refresh_money(self) -> None:
        self.refresh_panel()
        self.refresh_footer()

    def refresh_panel(self) -> None:
        selected = self.app.selected_id()
        if selected is None:
            self.right_stack.setCurrentIndex(0)
            return
        self.right_stack.setCurrentIndex(1)
        item = self.app.catalog[selected]
        qty = self.app.craft_qty.get(selected, 0)
        cost = plan(
            self.app.catalog, self.app.prices, self.app.buy, {selected: qty}
        ).total
        self.name_label.setText(f"{item.name} × {qty}")
        self.cost_label.setText(fmt(cost))
        self.unit_label.setText(f"за 1 шт: {fmt(cost / qty if qty else 0)}")
        self.graph.set_graph(
            build_graph(self.app.catalog, self.app.prices, self.app.buy, selected, qty)
        )

    def refresh_footer(self) -> None:
        selected = self.app.selected_id()
        if selected is None:
            self.total_label.setText("0")
            self.total_name.setText("предмет не выбран")
            clear_layout(self.chips_layout)
            return

        result = plan(
            self.app.catalog,
            self.app.prices,
            self.app.buy,
            {selected: self.app.craft_qty.get(selected, 0)},
        )
        self.total_label.setText(fmt(result.total))
        self.total_name.setText(
            f"{self.app.catalog[selected].name} × {self.app.craft_qty.get(selected, 0)}"
        )
        clear_layout(self.chips_layout)
        for item_id, qty in result.shop.items():
            item = self.app.catalog[item_id]
            sum_text = fmt(qty * self.app.prices[item_id])
            chip = QLabel(
                f"{item.name} <b>×{qty}</b> "
                f'<span style="color:{MUTED}">{sum_text}</span>'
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
        self.app.reset_craft()
        self.refresh_all()
        self.copy_button.setText("Копировать")

    def copy(self) -> None:
        selected = self.app.selected_id()
        if selected is None:
            return
        qty = self.app.craft_qty.get(selected, 0)
        result = plan(self.app.catalog, self.app.prices, self.app.buy, {selected: qty})
        lines = [
            f"{self.app.catalog[item_id].name} ×{quantity}"
            for item_id, quantity in result.shop.items()
        ]
        lines.append(f"Итого: {fmt(result.total)}")
        QGuiApplication.clipboard().setText("\n".join(lines))
        self.app.copied = True
        self.copy_button.setText("Скопировано")
