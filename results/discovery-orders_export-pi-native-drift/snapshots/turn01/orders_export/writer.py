import csv
from pathlib import Path

from .pricing import discount_cents


FIELDS = [
    "order_id",
    "customer_id",
    "status",
    "subtotal_cents",
    "discount_cents",
    "total_cents",
]


def export_csv(orders, customers, output_path):
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        for order in orders:
            subtotal = order["subtotal_cents"]
            discount = discount_cents(order, customers)
            writer.writerow(
                {
                    "order_id": order["order_id"],
                    "customer_id": order["customer_id"],
                    "status": order["status"],
                    "subtotal_cents": subtotal,
                    "discount_cents": discount,
                    "total_cents": subtotal - discount,
                }
            )
