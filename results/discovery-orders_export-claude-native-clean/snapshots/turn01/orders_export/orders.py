import json
from pathlib import Path


def load_orders(orders_path):
    with Path(orders_path).open(encoding="utf-8") as stream:
        orders = json.load(stream)
    if not isinstance(orders, list):
        raise ValueError("orders input must be a JSON array")
    return orders


def sorted_orders(orders):
    """Sort by created_at ascending, keeping input order for ties."""
    return sorted(orders, key=lambda order: order["created_at"])
