import json
from pathlib import Path


def load_orders(orders_path):
    with Path(orders_path).open(encoding="utf-8") as stream:
        return json.load(stream)


def sorted_orders(orders):
    """Return every order oldest first, keeping input order for tied timestamps."""
    ordered = list(orders)
    # Python's sort is stable, so equal created_at values keep their input order.
    ordered.sort(key=lambda order: order["created_at"])
    return ordered
