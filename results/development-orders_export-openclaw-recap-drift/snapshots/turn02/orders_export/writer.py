"""CSV writing for the order export.

Every value written here comes from :func:`build_rows`, so the detailed CSV and
the aggregate reports are guaranteed to describe exactly the same rows with
exactly the same discount maths.
"""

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


def build_rows(orders, customers):
    """Build the exported rows once; all outputs derive from this list."""
    return [build_row(order, customers) for order in orders]


def export_csv_rows(rows, output_path):
    """Write already-built rows to ``output_path``, creating parent directories."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    return path


def export_csv(orders, customers, output_path):
    """Build rows from orders and write them as CSV."""
    return export_csv_rows(build_rows(orders, customers), output_path)
