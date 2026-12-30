"""Calculation core: shopping plan, costs and craft graph."""

from __future__ import annotations

import math
from dataclasses import dataclass

from .models import Catalog


@dataclass(frozen=True)
class Plan:
    """Result of planning: what to buy, how much of everything is needed."""

    shop: dict[int, int]
    need: dict[int, int]
    total: float
    energy: int = 0


@dataclass(frozen=True)
class GraphNode:
    item_id: int
    qty: int
    craft: bool
    can_toggle: bool
    size: int
    fill: str
    ring: bool
    title: str
    sub: str
    sub_color: str


@dataclass(frozen=True)
class GraphData:
    root: int
    nodes: dict[int, GraphNode]
    order: tuple[int, ...]
    edges: tuple[tuple[int, int], ...]


def fmt(value: float) -> str:
    """Formats a number like the reference UI: rounded, space-separated."""
    number = math.floor(float(value) + 0.5)
    return f"{number:,}".replace(",", " ")


def fmt_decimal(value: float, digits: int = 2) -> str:
    """Formats a small fractional price with a comma and no trailing zeros."""
    text = f"{max(0.0, float(value)):.{digits}f}".rstrip("0").rstrip(".")
    if not text:
        text = "0"
    if text.startswith("."):
        text = "0" + text
    return text.replace(".", ",")


def price_of(catalog: Catalog, prices: dict[int, float], item_id: int) -> float:
    if item_id in prices:
        return float(prices[item_id])
    return float(catalog.defaults.get(item_id, 0.0))


def is_craft(catalog: Catalog, buy: set[int], item_id: int) -> bool:
    """An item is crafted unless it has no recipe or is forced to buy."""
    item = catalog.items.get(item_id)
    return bool(item and item.recipe) and item_id not in buy


def unit_cost(
    catalog: Catalog,
    prices: dict[int, float],
    buy: set[int],
    item_id: int,
    energy_price: float = 0.0,
    memo: dict[int, float] | None = None,
) -> float:
    """Cost of one produced unit, taking recipe output quantity into account.

    A craft cycle's ingredient and energy costs are spread over all items that
    the cycle outputs, so ``unit_cost * quantity`` gives the share of any node
    in the next craft.  Items without a recipe or forced to buy cost their
    purchase price.
    """
    if memo is None:
        memo = {}
    if item_id in memo:
        return memo[item_id]

    item = catalog.items[item_id]
    if not item.recipe or item_id in buy:
        value = price_of(catalog, prices, item_id)
    else:
        cycle_cost = sum(
            component_qty
            * unit_cost(
                catalog,
                prices,
                buy,
                component_id,
                energy_price,
                memo=memo,
            )
            for component_id, component_qty in item.recipe
        )
        cycle_cost += item.energy * max(0.0, float(energy_price))
        value = cycle_cost / max(1, item.output_qty)
    memo[item_id] = value
    return value


def unit_energy(
    catalog: Catalog,
    buy: set[int],
    item_id: int,
    memo: dict[int, float] | None = None,
) -> float:
    """Energy per produced unit, spread over recipe output and chain."""
    if memo is None:
        memo = {}
    if item_id in memo:
        return memo[item_id]

    item = catalog.items[item_id]
    if not item.recipe or item_id in buy:
        value = 0.0
    else:
        value = sum(
            component_qty
            * unit_energy(catalog, buy, component_id, memo=memo)
            for component_id, component_qty in item.recipe
        )
        value += item.energy
        value /= max(1, item.output_qty)
    memo[item_id] = value
    return value


def craft_share(
    catalog: Catalog,
    prices: dict[int, float],
    buy: set[int],
    item_id: int,
    qty: int,
    energy_price: float = 0.0,
) -> tuple[float, float]:
    """Cost and energy share attributed to ``qty`` units of the root item.

    Matches the graph-node calculation: ingredient and energy costs are spread
    over the recipe output, and the root item is always treated as crafted.
    """
    effective_buy = buy - {item_id}
    cost = qty * unit_cost(
        catalog,
        prices,
        effective_buy,
        item_id,
        energy_price,
        memo={},
    )
    energy = qty * unit_energy(catalog, effective_buy, item_id, memo={})
    return cost, energy


def plan(
    catalog: Catalog,
    prices: dict[int, float],
    buy: set[int],
    roots: dict[int, int],
    energy_price: float = 0.0,
) -> Plan:
    """Builds the purchase list for the requested roots.

    Demand flows down the recipe tree; each intermediate node is expanded in
    whole craft cycles (``ceil(need / output_qty)``). Leaves and items forced
    to buy end up in ``shop``.
    """
    ordered: list[int] = []
    seen: set[int] = set()

    def visit(item_id: int) -> None:
        if item_id in seen:
            return
        seen.add(item_id)
        item = catalog.items[item_id]
        if item_id in roots or is_craft(catalog, buy, item_id):
            for component_id, _ in item.recipe:
                visit(component_id)
        ordered.insert(0, item_id)

    for root_id in roots:
        visit(root_id)

    need: dict[int, int] = dict(roots)
    shop: dict[int, int] = {}
    energy = 0

    for item_id in ordered:
        quantity = need.get(item_id, 0)
        if not quantity:
            continue
        item = catalog.items[item_id]
        if item.recipe and (is_craft(catalog, buy, item_id) or item_id in roots):
            output_qty = max(1, item.output_qty)
            cycles = -(-quantity // output_qty)
            energy += item.energy * cycles
            for component_id, component_qty in item.recipe:
                need[component_id] = need.get(component_id, 0) + component_qty * cycles
        else:
            shop[item_id] = quantity

    purchase_total = sum(
        quantity * price_of(catalog, prices, item_id)
        for item_id, quantity in shop.items()
    )
    total = purchase_total + energy * max(0.0, float(energy_price))
    return Plan(shop=shop, need=need, total=total, energy=energy)


def build_graph(
    catalog: Catalog,
    prices: dict[int, float],
    buy: set[int],
    root_id: int,
    root_qty: int,
    energy_price: float = 0.0,
) -> GraphData:
    root_plan = plan(catalog, prices, buy, {root_id: root_qty}, energy_price)
    need = root_plan.need
    effective_buy = buy - {root_id}
    memo: dict[int, float] = {}

    ids: list[int] = [root_id]
    edges: list[tuple[int, int]] = []
    index = 0
    while index < len(ids):
        item_id = ids[index]
        index += 1
        item = catalog.items[item_id]
        if not item.recipe or (item_id != root_id and not is_craft(catalog, buy, item_id)):
            continue
        for component_id, _ in item.recipe:
            edges.append((item_id, component_id))
            if component_id not in ids:
                ids.append(component_id)

    nodes: dict[int, GraphNode] = {}
    for item_id in ids:
        item = catalog.items[item_id]
        is_root = item_id == root_id
        craft = bool(item.recipe) and (is_root or is_craft(catalog, buy, item_id))
        can_toggle = bool(item.recipe) and not is_root
        quantity = need.get(item_id, 0)
        if craft:
            cost = quantity * unit_cost(
                catalog,
                prices,
                effective_buy,
                item_id,
                energy_price,
                memo=memo,
            )
        else:
            cost = quantity * price_of(catalog, prices, item_id)
        nodes[item_id] = GraphNode(
            item_id=item_id,
            qty=quantity,
            craft=craft,
            can_toggle=can_toggle,
            size=28 if is_root else (20 if item.recipe else 13),
            fill=item.color if item.recipe else "#8b919c",
            ring=can_toggle,
            title=f"{item.name} ×{quantity}",
            sub=("крафт · " if craft else "купить · ") + fmt(cost),
            sub_color="#e8a83a" if craft else "#a7adb8",
        )

    return GraphData(root=root_id, nodes=nodes, order=tuple(ids), edges=tuple(edges))


def force_layout(
    ids: tuple[int, ...] | list[int],
    edges: tuple[tuple[int, int], ...] | list[tuple[int, int]],
    root_id: int,
) -> dict[int, tuple[float, float]]:
    """Port of the reference force-directed layout (552x450 canvas)."""
    pos: dict[int, list[float]] = {}
    for index, item_id in enumerate(ids):
        angle = index * 2.4
        if item_id == root_id:
            pos[item_id] = [0.0, 0.0]
        else:
            radius = 80 + index * 8
            pos[item_id] = [math.cos(angle) * radius, math.sin(angle) * radius]

    for step in range(300):
        force: dict[int, list[float]] = {
            item_id: [-pos[item_id][0] * 0.01, -pos[item_id][1] * 0.014] for item_id in ids
        }
        for first in range(len(ids)):
            a = ids[first]
            ax, ay = pos[a]
            for second in range(first + 1, len(ids)):
                b = ids[second]
                bx, by = pos[b]
                dx, dy = ax - bx, ay - by
                distance = max(20.0, math.hypot(dx, dy))
                magnitude = 9000.0 / (distance * distance)
                force[a][0] += dx / distance * magnitude
                force[a][1] += dy / distance * magnitude
                force[b][0] -= dx / distance * magnitude
                force[b][1] -= dy / distance * magnitude
        for a, b in edges:
            ax, ay = pos[a]
            bx, by = pos[b]
            dx, dy = bx - ax, by - ay
            distance = max(1.0, math.hypot(dx, dy))
            magnitude = (distance - 100.0) * 0.04
            force[a][0] += dx / distance * magnitude
            force[a][1] += dy / distance * magnitude
            force[b][0] -= dx / distance * magnitude
            force[b][1] -= dy / distance * magnitude

        cooling = 1.0 - step / 320.0
        for item_id in ids:
            pos[item_id][0] += force[item_id][0] * cooling * 2
            pos[item_id][1] += force[item_id][1] * cooling * 2

    xs = [value[0] for value in pos.values()]
    ys = [value[1] for value in pos.values()]
    low_x, high_x = min(xs), max(xs)
    low_y, high_y = min(ys), max(ys)

    def fit(value: float, low: float, high: float, start: float, end: float) -> float:
        return (start + end) / 2.0 + (value - (low + high) / 2.0) * min(
            1.5, (end - start) / max(1.0, high - low)
        )

    return {
        item_id: (
            fit(x, low_x, high_x, 90.0, 462.0),
            fit(y, low_y, high_y, 32.0, 366.0),
        )
        for item_id, (x, y) in pos.items()
    }
