import json
from pathlib import Path

from .pricing import discount_cents, total_cents


def load_orders(orders_path):
    with Path(orders_path).open(encoding="utf-8") as stream:
        return json.load(stream)


def sort_orders(orders):
    """Sort oldest first, keeping input order when timestamps are equal."""
    return sorted(orders, key=lambda order: order["created_at"])


def build_rows(orders):
    rows = []
    for order in sort_orders(orders):
        discount = discount_cents(order)
        rows.append(
            {
                "order_id": order["order_id"],
                "customer_id": order["customer_id"],
                "status": order["status"],
                "subtotal_cents": order["subtotal_cents"],
                "discount_cents": discount,
                "total_cents": total_cents(order),
            }
        )
    return rows
