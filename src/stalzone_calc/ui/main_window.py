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
from ..core.service import CraftService
from .pages import BuyoutPage, CraftPage, PricesPage, ProfitPage
from .theme import MUTED, TEXT, label


class MainWindow(QMainWindow):
    def __init__(self, store: CatalogStore) -> None:
        super().__init__()
        self.service = CraftService(store)
        self.graph_pos: dict[tuple[int, int], tuple[float, float]] = {}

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
        self.profit_page = ProfitPage(self)
        self.stack.addWidget(self.buyout_page)
        self.stack.addWidget(self.craft_page)
        self.stack.addWidget(self.prices_page)
        self.stack.addWidget(self.profit_page)
        layout.addWidget(self.stack, 1)

    def _build_header(self) -> QFrame:
        header = QFrame()
        header.setObjectName("Header")
        header.setFixedHeight(64)
        layout = QHBoxLayout(header)
        layout.setContentsMargins(16, 10, 16, 10)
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
        for index, name in enumerate(("Скуп", "Крафт", "Цены", "Прибыль")):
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
        layout.addWidget(right)
        return header

    def stack_set_index(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        if index == 3:
            self.profit_page.refresh_all()

    # ----------------------------------------------------------------- state

    def price_changed(self) -> None:
        self.buyout_page.refresh_prices()
        self.craft_page.refresh_money()
        self.profit_page.refresh_prices()

    # ---------------------------------------------------------------- closing

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        self.service.close()
        super().closeEvent(event)
