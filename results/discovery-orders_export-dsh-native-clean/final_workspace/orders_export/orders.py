import json
from pathlib import Path


def load_orders(orders_path):
    """Load the order list from a JSON file."""
    with Path(orders_path).open(encoding="utf-8") as stream:
        orders = json.load(stream)
    if not isinstance(orders, list):
        raise ValueError("orders input must be a JSON array")
    return orders


def sort_orders(orders):
    """Sort by created_at ascending, preserving input order for equal timestamps."""
    return sorted(orders, key=lambda order: order["created_at"])
