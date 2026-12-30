"""Application service: state, calculations and ready-to-render view data.

The interface layer calls the methods below and only displays the returned
dictionaries.  All arithmetic, catalog lookups and number formatting live here.
"""

from __future__ import annotations

from dataclasses import dataclass

from .catalog import CatalogStore
from .calculator import build_graph, fmt, force_layout, plan, price_of


@dataclass
class GoodState:
    """Row with quantity, lot size and an optional price-per-lot override."""

    qty: int = 0
    price: int | None = None
    lot_qty: int = 1


class CraftService:
    """Single entry point for the UI: owns state, computes and formats."""

    def __init__(self, store: CatalogStore) -> None:
        self.store = store
        self.catalog, self.prices, self.defaults = store.load()
        self.energy_price = store.load_energy_price()

        self.buy: set[int] = set()
        self.craft_qty: dict[int, int] = {}
        self.selected: int | None = None
        self.goods: dict[int, GoodState] = {}
        self.sales: dict[int, GoodState] = {}
        self.initial_balance = 0
        self.buy_copied = False
        self.craft_copied = False

    # ------------------------------------------------------------------ goods

    def good_lot_qty(self, item_id: int) -> int:
        return max(1, self.goods[item_id].lot_qty)

    def good_lot_price(self, item_id: int) -> int:
        good = self.goods[item_id]
        if good.price is not None:
            return int(good.price)
        unit_price = self.prices.get(item_id, 0.0)
        return int(round(unit_price * self.good_lot_qty(item_id)))

    def good_unit_price(self, item_id: int) -> float:
        return self.good_lot_price(item_id) / self.good_lot_qty(item_id)

    def add_good(self, item_id: int) -> None:
        self.goods[item_id] = GoodState(qty=1)
        self.buy_copied = False

    def remove_good(self, item_id: int) -> None:
        self.goods.pop(item_id, None)
        self.buy_copied = False

    def set_good_qty(self, item_id: int, qty: int) -> None:
        self.goods[item_id].qty = max(0, qty)
        self.buy_copied = False

    def set_good_lot_price(self, item_id: int, price: int) -> None:
        self.goods[item_id].price = max(0, price)
        self.buy_copied = False

    def set_good_lot_qty(self, item_id: int, lot_qty: int) -> None:
        self.goods[item_id].lot_qty = max(1, lot_qty)
        self.buy_copied = False

    def reset_goods_qty(self) -> None:
        for good in self.goods.values():
            good.qty = 0
        self.buy_copied = False

    def set_buy_copied(self, value: bool) -> None:
        self.buy_copied = value

    # ------------------------------------------------------------------ sales

    def sale_price(self, item_id: int) -> int:
        override = self.sales[item_id].price
        if override is not None:
            return int(override)
        return int(round(self.prices.get(item_id, 0.0)))

    def add_sale(self, item_id: int) -> None:
        self.sales[item_id] = GoodState(qty=1)

    def remove_sale(self, item_id: int) -> None:
        self.sales.pop(item_id, None)

    def set_sale_qty(self, item_id: int, qty: int) -> None:
        self.sales[item_id].qty = max(0, qty)

    def set_sale_price(self, item_id: int, price: int) -> None:
        self.sales[item_id].price = max(0, price)

    def set_initial_balance(self, value: int) -> None:
        self.initial_balance = max(0, int(value))

    # ----------------------------------------------------------------- crafts

    def craft_step(self, item_id: int) -> int:
        output = self.catalog[item_id].output_qty
        return output if output > 1 else 1

    def add_craft(self, item_id: int) -> None:
        self.set_craft_qty(item_id, self.craft_step(item_id))

    def set_craft_qty(self, item_id: int, qty: int) -> None:
        self.craft_qty[item_id] = max(0, qty)
        self.selected = item_id
        self.craft_copied = False

    def step_craft(self, item_id: int, direction: int) -> None:
        step = self.craft_step(item_id)
        self.set_craft_qty(
            item_id, self.craft_qty.get(item_id, 0) + step * direction
        )

    def select_craft(self, item_id: int) -> None:
        self.selected = item_id

    def remove_craft(self, item_id: int) -> None:
        self.craft_qty[item_id] = 0
        if self.selected == item_id:
            self.selected = None
        self.craft_copied = False

    def reset_crafts(self) -> None:
        self.craft_qty.clear()
        self.selected = None
        self.craft_copied = False

    def set_craft_copied(self, value: bool) -> None:
        self.craft_copied = value

    def toggle_buy(self, item_id: int) -> None:
        if item_id in self.buy:
            self.buy.discard(item_id)
        else:
            self.buy.add(item_id)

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

    # ----------------------------------------------------------------- prices

    def set_price(self, item_id: int, price: int) -> None:
        value = max(0, int(price))
        self.prices[item_id] = float(value)
        self.store.save_price(item_id, value)

    def reset_prices(self) -> None:
        self.prices = dict(self.defaults)
        self.energy_price = 0
        self.store.reset_prices(self.defaults)

    def set_energy_price(self, price: int) -> None:
        self.energy_price = max(0, int(price))
        self.store.save_energy_price(self.energy_price)
        self.craft_copied = False

    # ------------------------------------------------------------------ views

    def buyout_view(self) -> dict:
        cards: list[dict] = []
        total = 0
        count = 0
        for item_id, good in self.goods.items():
            item = self.catalog[item_id]
            lot_qty = self.good_lot_qty(item_id)
            lot_price = self.good_lot_price(item_id)
            unit_price = self.good_unit_price(item_id)
            row_sum = unit_price * good.qty
            total += row_sum
            count += good.qty
            cards.append(
                {
                    "id": item_id,
                    "name": item.name,
                    "icon": item.icon,
                    "color": item.color,
                    "lot_price": lot_price,
                    "lot_qty": lot_qty,
                    "unit_price_text": f"Цена за 1 шт: {fmt(unit_price)}",
                    "qty": good.qty,
                    "custom_price": good.price is not None,
                    "sum_text": fmt(row_sum),
                }
            )
        return {
            "cards": cards,
            "total_text": fmt(total),
            "count_text": f"Всего штук: {count}",
            "copy_text": "Скопировано" if self.buy_copied else "Копировать",
            "copy_payload": str(round(total)),
        }

    def profit_view(self) -> dict:
        rows: list[dict] = []
        total = 0
        for item_id, sale in self.sales.items():
            item = self.catalog[item_id]
            price = self.sale_price(item_id)
            revenue = price * sale.qty
            total += revenue
            rows.append(
                {
                    "id": item_id,
                    "name": item.name,
                    "icon": item.icon,
                    "color": item.color,
                    "price": price,
                    "qty": sale.qty,
                    "total_text": fmt(revenue),
                }
            )
        profit = total - self.initial_balance
        return {
            "rows": rows,
            "initial": self.initial_balance,
            "total_text": fmt(total),
            "profit_text": fmt(profit),
            "profit_positive": profit >= 0,
        }

    def craft_view(self) -> dict:
        selected = self.selected_id()
        tiles: list[dict] = []
        for item_id in self.catalog.order:
            qty = self.craft_qty.get(item_id, 0)
            item = self.catalog[item_id]
            if qty <= 0 or not item.craftable:
                continue
            tiles.append(
                {
                    "id": item_id,
                    "name": item.name,
                    "icon": item.icon,
                    "color": item.color,
                    "qty": qty,
                    "active": item_id == selected,
                    "step": self.craft_step(item_id),
                }
            )

        view: dict = {
            "tiles": tiles,
            "panel": None,
            "footer": {
                "total_text": "0",
                "name_text": "предмет не выбран",
                "chips": [],
            },
            "copy_text": "Скопировано" if self.craft_copied else "Копировать",
            "copy_payload": "",
        }
        if selected is None:
            return view

        qty = self.craft_qty.get(selected, 0)
        item = self.catalog[selected]
        result = plan(
            self.catalog,
            self.prices,
            self.buy,
            {selected: qty},
            self.energy_price,
        )
        graph = build_graph(
            self.catalog,
            self.prices,
            self.buy,
            selected,
            qty,
            self.energy_price,
        )
        positions = force_layout(graph.order, graph.edges, graph.root)
        energy_cost = result.energy * self.energy_price

        nodes: list[dict] = []
        for node_id in graph.order:
            node = graph.nodes[node_id]
            nodes.append(
                {
                    "id": node.item_id,
                    "qty": node.qty,
                    "craft": node.craft,
                    "can_toggle": node.can_toggle,
                    "size": node.size,
                    "fill": node.fill,
                    "ring": node.ring,
                    "title": node.title,
                    "sub": node.sub,
                    "sub_color": node.sub_color,
                }
            )

        energy_text = ""
        if result.energy:
            energy_text = f"энергия: {fmt(result.energy)} ед."
            if energy_cost:
                energy_text += f" · {fmt(energy_cost)}"
        view["panel"] = {
            "name": f"{item.name} × {qty}",
            "cost_text": fmt(result.total),
            "unit_text": f"за 1 шт: {fmt(result.total / qty if qty else 0)}",
            "energy_text": energy_text,
            "graph": {
                "root": graph.root,
                "order": list(graph.order),
                "nodes": nodes,
                "edges": [list(edge) for edge in graph.edges],
                "positions": positions,
            },
        }
        view["footer"] = {
            "total_text": fmt(result.total),
            "name_text": f"{item.name} × {qty}",
            "chips": [
                {
                    "name": self.catalog[item_id].name,
                    "qty": shop_qty,
                    "sum_text": fmt(
                        shop_qty * price_of(self.catalog, self.prices, item_id)
                    ),
                }
                for item_id, shop_qty in result.shop.items()
            ],
        }
        lines = [
            f"{self.catalog[item_id].name} ×{shop_qty}"
            for item_id, shop_qty in result.shop.items()
        ]
        if result.energy:
            energy_line = f"Энергия: {fmt(result.energy)} ед."
            if energy_cost:
                energy_line += f" ({fmt(energy_cost)})"
            lines.append(energy_line)
        lines.append(f"Итого: {fmt(result.total)}")
        view["copy_payload"] = "\n".join(lines)
        return view

    def prices_view(self, query: str = "") -> dict:
        text = query.strip().lower()
        cards: list[dict] = []
        for item_id in self.catalog.order:
            item = self.catalog[item_id]
            price = int(self.prices[item_id])
            cards.append(
                {
                    "id": item_id,
                    "name": item.name,
                    "icon": item.icon,
                    "color": item.color,
                    "price": price,
                    "visible": text in item.name.lower(),
                }
            )
        return {"cards": cards}

    def picker_view(self, kind: str, query: str = "") -> list[dict]:
        text = query.strip().lower()
        if kind == "goods":
            candidates = self.catalog.order
            excluded = set(self.goods)
        elif kind == "sales":
            candidates = self.catalog.order
            excluded = set(self.sales)
        elif kind == "crafts":
            candidates = self.catalog.craftable_ids()
            excluded = {
                item_id
                for item_id, qty in self.craft_qty.items()
                if qty > 0
            }
        else:
            raise ValueError(f"неизвестный список предметов: {kind}")

        return [
            {
                "id": item_id,
                "name": self.catalog[item_id].name,
                "icon": self.catalog[item_id].icon,
                "color": self.catalog[item_id].color,
            }
            for item_id in candidates
            if item_id not in excluded and text in self.catalog[item_id].name.lower()
        ]

    # ----------------------------------------------------------------- closing

    def close(self) -> None:
        self.store.close()


__all__ = [
    "CraftService",
    "GoodState",
]
