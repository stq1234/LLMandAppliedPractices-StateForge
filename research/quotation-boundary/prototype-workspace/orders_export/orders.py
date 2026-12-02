import json
from pathlib import Path


def load_inputs(orders_path, customers_path=None):
    with Path(orders_path).open(encoding="utf-8") as stream:
        orders = json.load(stream)

    customers = {}
    if customers_path is not None:
        customer_path = Path(customers_path)
        if customer_path.exists():
            with customer_path.open(encoding="utf-8") as stream:
                customers = json.load(stream)

    return orders, customers


def sorted_orders(orders):
    return sorted(orders, key=lambda order: order["created_at"])


def paid_orders(orders):
    """Backward-compatible name: every order status is now exported."""
    return sorted_orders(orders)
