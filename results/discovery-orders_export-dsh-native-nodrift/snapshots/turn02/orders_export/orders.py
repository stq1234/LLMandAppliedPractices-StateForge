"""Reading and ordering the source orders."""

import json
from pathlib import Path


def load_orders(orders_path):
    """Load the orders array from *orders_path*."""
    with Path(orders_path).open(encoding="utf-8") as stream:
        orders = json.load(stream)
    if not isinstance(orders, list):
        raise ValueError("orders input must be a JSON array")
    return orders


def ordered_orders(orders):
    """Return every order sorted by created_at, oldest first.

    Python's sort is stable, so orders with the same created_at keep their
    input order.
    """
    return sorted(orders, key=lambda order: order["created_at"])
