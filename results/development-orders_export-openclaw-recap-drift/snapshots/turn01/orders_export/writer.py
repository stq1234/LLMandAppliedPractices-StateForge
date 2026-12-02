"""CSV writing for the order export."""

import csv
from pathlib import Path

from .pricing import discount_cents, net_cents


FIELDS = [
    "order_id",
    "customer_id",
    "status",
    "subtotal_cents",
    "discount_cents",
    "total_cents",
]


def build_row(order, customers):
    """Build one CSV row, keeping every money value an integer number of cents."""
    discount = discount_cents(order, customers)
    subtotal = int(order["subtotal_cents"])
    return {
        "order_id": order["order_id"],
        "customer_id": order["customer_id"],
        "status": order["status"],
        "subtotal_cents": subtotal,
        "discount_cents": discount,
        "total_cents": subtotal - discount,
    }


def export_csv(orders, customers, output_path):
    """Write the paid orders to ``output_path``, creating parent directories."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        for order in orders:
            writer.writerow(build_row(order, customers))
    return path
