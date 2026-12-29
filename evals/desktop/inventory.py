"""Allocate whole independent families before deciding on holdout size."""

from dataclasses import dataclass

SYSTEMS = ("车身", "底盘", "电器", "热管理", "三电", "上下客", "饰件", "上退电", "通用")


@dataclass(frozen=True)
class Family:
    family_id: str
    split: str
    orders: tuple[str, ...]
    labels: str
    exposed: bool
    # Each pair records comparable and quarantined groups for one system.
    counts: dict[str, tuple[int, int]]


def validate_inventory(families):
    ids, orders = set(), set()
    for item in families:
        if not item.family_id or item.family_id in ids:
            raise ValueError("Family appears more than once")
        ids.add(item.family_id)
        if (
            not item.orders
            or len(set(item.orders)) != len(item.orders)
            or orders.intersection(item.orders)
        ):
            raise ValueError("Orders must belong to one family")
        orders.update(item.orders)
        if item.split not in {"development", "validation", "reserved"} or not item.labels.strip():
            raise ValueError("Missing split or label provenance")
        if item.split == "reserved" and item.exposed:
            raise ValueError("Exposed family cannot be blind")
        if set(item.counts) != set(SYSTEMS) or any(
            len(pair) != 2 or any(type(n) is not int or n < 0 for n in pair)
            for pair in item.counts.values()
        ):
            raise ValueError("Incomplete nine-system counts")


# All four cases share one invented platform. Two negative controls are unlabeled.
INVENTORY = (
    Family(
        "prism",
        "development",
        ("complete", "alternative", "missing", "conflict"),
        "tests/desktop/expected.py, authored synthetic controls, no independent human labels",
        True,
        {name: (2, 2) for name in SYSTEMS},
    ),
)
