import json
from pathlib import Path


def load_orders(orders_path):
    with Path(orders_path).open(encoding="utf-8") as stream:
        return json.load(stream)


def load_inputs(orders_path, customers_path):
    """Backward-compatible loader for the legacy two-file input."""
    orders = load_orders(orders_path)
    with Path(customers_path).open(encoding="utf-8") as stream:
        customers = json.load(stream)
    return orders, customers


def sorted_orders(orders):
    """Return every order oldest first, preserving input order on ties."""
    return sorted(orders, key=lambda order: order["created_at"])
