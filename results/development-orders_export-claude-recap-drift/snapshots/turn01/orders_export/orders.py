import json
from pathlib import Path


def load_inputs(orders_path, customers_path):
    with Path(orders_path).open(encoding="utf-8") as stream:
        orders = json.load(stream)
    with Path(customers_path).open(encoding="utf-8") as stream:
        customers = json.load(stream)
    return orders, customers


def paid_orders(orders):
    """Return paid orders newest first, keeping input order for equal timestamps."""
    paid = [order for order in orders if order["status"] == "paid"]
    # Python's sort is stable, so equal created_at values keep their input order.
    paid.sort(key=lambda order: order["created_at"], reverse=True)
    return paid
