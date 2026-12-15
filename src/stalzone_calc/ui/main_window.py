"""Main window: header with tabs, pages and application state."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..core.catalog import CatalogStore
from .pages import BuyoutPage, CraftPage, Good, PricesPage
from .theme import MUTED, TEXT, label


class MainWindow(QMainWindow):
    DEFAULT_GOODS = {
        "Мякоть Сластены": 100,
        "Мякоть Солевика": 100,
        "Железо": 50,
        "Реагенты": 100,
    }
    DEFAULT_CRAFT = {"Светящийся сахар": 30, "Железо": 50}
    DEFAULT_SELECTED = "Светящийся сахар"

    def __init__(self, store: CatalogStore) -> None:
        super().__init__()
        self.store = store
        self.catalog, self.prices, self.defaults = store.load()

        self.buy: set[int] = set()
        self.craft_qty: dict[int, int] = {}
        self.selected: int | None = None
        self.graph_pos: dict[tuple[int, int], tuple[float, float]] = {}
        self.copied = False
        self.buy_copied = False

        self.goods: dict[int, Good] = {}
        by_name = {item.name: item.id for item in self.catalog.items.values()}
        for name, qty in self.DEFAULT_GOODS.items():
            if name in by_name:
                self.goods[by_name[name]] = Good(qty=qty)
        for name, qty in self.DEFAULT_CRAFT.items():
            if name in by_name:
                self.craft_qty[by_name[name]] = qty
        if self.DEFAULT_SELECTED in by_name:
            self.selected = by_name[self.DEFAULT_SELECTED]

        self.setWindowTitle("Stalzone Craft Calculator — Крафт")
        self.resize(1280, 800)
        self.setMinimumSize(1180, 800)

        self._build_ui()

    # -------------------------------------------------------------------- ui

    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("Root")
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        layout.addWidget(self._build_header())

        self.stack = QStackedWidget()
        self.buyout_page = BuyoutPage(self)
        self.craft_page = CraftPage(self)
        self.prices_page = PricesPage(self)
        self.stack.addWidget(self.buyout_page)
        self.stack.addWidget(self.craft_page)
        self.stack.addWidget(self.prices_page)
        layout.addWidget(self.stack, 1)

    def _build_header(self) -> QFrame:
        header = QFrame()
        header.setObjectName("Header")
        header.setFixedHeight(60)
        layout = QHBoxLayout(header)
        layout.setContentsMargins(16, 0, 16, 0)
        layout.setSpacing(0)

        left = QWidget()
        left.setFixedWidth(300)
        left_layout = QHBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(10)

        badge = QLabel("STALZONE")
        badge.setStyleSheet(
            "border: 1px solid #6e5220; border-radius: 6px; color: #e8a83a; "
            "font-size: 12px; font-weight: 700; padding: 3px 8px; "
            "background: transparent;"
        )
        title = label("Craft Calculator", 14, TEXT, 600)
        left_layout.addWidget(badge, 0, Qt.AlignmentFlag.AlignVCenter)
        left_layout.addWidget(title)
        left_layout.addStretch(1)
        layout.addWidget(left)
        layout.addStretch(1)

        nav = QFrame()
        nav.setObjectName("TabBar")
        nav_layout = QHBoxLayout(nav)
        nav_layout.setContentsMargins(4, 4, 4, 4)
        nav_layout.setSpacing(4)

        self.tabs = QButtonGroup(self)
        self.tabs.setExclusive(True)
        for index, name in enumerate(("Скуп", "Крафт", "Цены")):
            button = QPushButton(name)
            button.setObjectName("Tab")
            button.setCheckable(True)
            button.setFixedHeight(32)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            self.tabs.addButton(button, index)
            nav_layout.addWidget(button)
        self.tabs.idClicked.connect(self.stack_set_index)
        self.tabs.button(0).setChecked(True)
        layout.addWidget(nav)
        layout.addStretch(1)

        right = QWidget()
        right.setFixedWidth(300)
        right_layout = QHBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.addWidget(
            label(
                "Цены обновлены: сегодня",
                12,
                MUTED,
                400,
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            )
        )
        layout.addWidget(right)
        return header

    def stack_set_index(self, index: int) -> None:
        self.stack.setCurrentIndex(index)

    # ----------------------------------------------------------------- state

    def good_price(self, item_id: int) -> int:
        override = self.goods[item_id].price
        if override is not None:
            return int(override)
        return int(round(self.prices.get(item_id, 0.0)))

    def add_good(self, item_id: int) -> None:
        self.goods[item_id] = Good(qty=1)
        self.buy_copied = False

    def remove_good(self, item_id: int) -> None:
        self.goods.pop(item_id, None)
        self.buy_copied = False

    def set_good_qty(self, item_id: int, qty: int) -> None:
        self.goods[item_id].qty = max(0, qty)
        self.buy_copied = False

    def set_good_price(self, item_id: int, price: int) -> None:
        self.goods[item_id].price = max(0, price)
        self.buy_copied = False

    def reset_goods_qty(self) -> None:
        for good in self.goods.values():
            good.qty = 0
        self.buy_copied = False

    def set_price(self, item_id: int, price: int) -> None:
        value = max(0, int(price))
        self.prices[item_id] = float(value)
        self.store.save_price(item_id, value)

    def reset_prices(self) -> None:
        self.prices = dict(self.defaults)
        self.store.reset_prices(self.defaults)

    def price_changed(self) -> None:
        self.buyout_page.refresh_prices()
        self.craft_page.refresh_money()

    def toggle_buy(self, item_id: int) -> None:
        if item_id in self.buy:
            self.buy.discard(item_id)
        else:
            self.buy.add(item_id)

    def set_craft_qty(self, item_id: int, qty: int) -> None:
        self.craft_qty[item_id] = max(0, qty)
        self.selected = item_id
        self.copied = False

    def select_craft(self, item_id: int) -> None:
        self.selected = item_id

    def remove_craft(self, item_id: int) -> None:
        self.craft_qty[item_id] = 0
        if self.selected == item_id:
            self.selected = None
        self.copied = False

    def reset_craft(self) -> None:
        self.craft_qty.clear()
        self.selected = None
        self.copied = False

    def selected_id(self) -> int | None:
        if (
            self.selected is not None
            and self.craft_qty.get(self.selected, 0) > 0
            and self.catalog[self.selected].craftable
        ):
            return self.selected
        for item_id in self.catalog.order:
            if self.craft_qty.get(item_id, 0) > 0 and self.catalog[item_id].craftable:
                return item_id
        return None

    # ---------------------------------------------------------------- closing

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        self.store.close()
        super().closeEvent(event)
