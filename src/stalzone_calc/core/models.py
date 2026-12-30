"""Data structures for the craft catalog."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Item:
    """One item from the catalog.

    ``recipe`` contains ``(component_id, quantity)`` pairs and is empty for
    items that cannot be crafted. ``output_qty`` is how many units a single
    craft cycle produces.
    """

    id: int
    name: str
    key: str = ""
    icon: str = "box"
    color: str = "#8b919c"
    output_qty: int = 1
    energy: int = 0
    recipe: tuple[tuple[int, int], ...] = ()

    @property
    def craftable(self) -> bool:
        return bool(self.recipe)


@dataclass(frozen=True)
class Catalog:
    """All items plus the insertion order used by the interface."""

    items: dict[int, Item] = field(default_factory=dict)
    order: tuple[int, ...] = ()
    defaults: dict[int, float] = field(default_factory=dict)
    colors: dict[str, str] = field(default_factory=dict)

    def __getitem__(self, item_id: int) -> Item:
        return self.items[item_id]

    def get(self, item_id: int) -> Item | None:
        return self.items.get(item_id)

    def craftable_ids(self) -> list[int]:
        return [item_id for item_id in self.order if self.items[item_id].craftable]

    def name(self, item_id: int) -> str:
        item = self.items.get(item_id)
        return item.name if item else ""
