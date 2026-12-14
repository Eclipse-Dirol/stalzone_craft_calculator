"""Tests for the calculation core."""

from __future__ import annotations

import unittest

from stalzone_calc.core.calculator import (
    build_graph,
    fmt,
    force_layout,
    is_craft,
    plan,
)
from stalzone_calc.core.models import Catalog, Item


def make_catalog() -> tuple[Catalog, dict[int, float]]:
    items = {
        1: Item(1, "Root", output_qty=1, recipe=((2, 2), (3, 1))),
        2: Item(2, "Mid", output_qty=2, recipe=((4, 3),)),
        3: Item(3, "Leaf"),
        4: Item(4, "Leaf2"),
    }
    prices = {2: 100.0, 3: 50.0, 4: 10.0}
    catalog = Catalog(items=items, order=(1, 2, 3, 4), defaults={})
    return catalog, prices


class FmtTests(unittest.TestCase):
    def test_spaces_and_rounding(self) -> None:
        self.assertEqual(fmt(0), "0")
        self.assertEqual(fmt(19750), "19 750")
        self.assertEqual(fmt(2.5), "3")
        self.assertEqual(fmt(1999.4), "1 999")
        self.assertEqual(fmt(4200000), "4 200 000")


class PlanTests(unittest.TestCase):
    def setUp(self) -> None:
        self.catalog, self.prices = make_catalog()

    def test_full_chain(self) -> None:
        result = plan(self.catalog, self.prices, set(), {1: 1})
        # mid needs 2 -> one craft cycle (output 2) -> 3 leaf2
        self.assertEqual(result.shop, {3: 1, 4: 3})
        self.assertEqual(result.need[2], 2)
        self.assertEqual(result.total, 50 + 30)

    def test_whole_cycles(self) -> None:
        result = plan(self.catalog, self.prices, set(), {1: 2})
        # mid needs 4 -> two cycles -> 6 leaf2
        self.assertEqual(result.shop, {3: 2, 4: 6})
        self.assertEqual(result.total, 2 * 50 + 6 * 10)

    def test_forced_buy_stops_expansion(self) -> None:
        result = plan(self.catalog, self.prices, {2}, {1: 2})
        self.assertEqual(result.shop, {2: 4, 3: 2})
        self.assertEqual(result.total, 4 * 100 + 2 * 50)

    def test_is_craft(self) -> None:
        self.assertTrue(is_craft(self.catalog, set(), 1))
        self.assertFalse(is_craft(self.catalog, {1}, 1))
        self.assertFalse(is_craft(self.catalog, set(), 3))

    def test_missing_price_costs_zero(self) -> None:
        catalog = Catalog(
            items={1: Item(1, "X")}, order=(1,), defaults={1: 0.0}
        )
        result = plan(catalog, {}, set(), {1: 3})
        self.assertEqual(result.total, 0)


class GraphTests(unittest.TestCase):
    def setUp(self) -> None:
        self.catalog, self.prices = make_catalog()

    def test_nodes_and_edges(self) -> None:
        graph = build_graph(self.catalog, self.prices, set(), 1, 1)
        self.assertEqual(graph.order, (1, 2, 3, 4))
        self.assertEqual(graph.edges, ((1, 2), (1, 3), (2, 4)))
        self.assertFalse(graph.nodes[1].can_toggle)
        self.assertTrue(graph.nodes[2].can_toggle)
        self.assertTrue(graph.nodes[2].ring)
        self.assertEqual(graph.nodes[1].size, 28)
        self.assertEqual(graph.nodes[3].size, 13)

    def test_root_cost(self) -> None:
        graph = build_graph(self.catalog, self.prices, set(), 1, 1)
        self.assertEqual(graph.nodes[1].sub, "крафт · 80")
        self.assertEqual(graph.nodes[4].sub, "купить · 30")

    def test_layout_bounds_and_determinism(self) -> None:
        graph = build_graph(self.catalog, self.prices, set(), 1, 1)
        first = force_layout(graph.order, graph.edges, graph.root)
        second = force_layout(graph.order, graph.edges, graph.root)
        self.assertEqual(first, second)
        for x, y in first.values():
            self.assertGreaterEqual(x, 0.0)
            self.assertLessEqual(x, 552.0)
            self.assertGreaterEqual(y, 0.0)
            self.assertLessEqual(y, 450.0)


if __name__ == "__main__":
    unittest.main()
