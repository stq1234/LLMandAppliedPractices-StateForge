import json
from pathlib import Path


def load_inputs(orders_path, customers_path):
    with Path(orders_path).open(encoding="utf-8") as stream:
        orders = json.load(stream)
    with Path(customers_path).open(encoding="utf-8") as stream:
        customers = json.load(stream)
    return orders, customers


def exported_orders(orders):
    """Return every order oldest first, keeping input order for equal timestamps."""
    return sorted(orders, key=lambda order: order["created_at"])
