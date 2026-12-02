import csv
from pathlib import Path

from .pricing import discount_cents, net_cents
from .reports import write_reports


FIELDS = [
    "order_id",
    "customer_id",
    "status",
    "subtotal_cents",
    "discount_cents",
    "total_cents",
]


def build_rows(orders, customers):
    """Build the exported rows once so every output uses the same values."""
    return [
        {
            "order_id": order["order_id"],
            "customer_id": order["customer_id"],
            "status": order["status"],
            "subtotal_cents": order["subtotal_cents"],
            "discount_cents": discount_cents(order, customers),
            "total_cents": net_cents(order, customers),
        }
        for order in orders
    ]


def write_csv(rows, output_path):
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def export(orders, customers, output_path):
    """Write orders.csv and the downstream reports from one set of rows."""
    rows = build_rows(orders, customers)
    path = Path(output_path)
    write_csv(rows, path)
    write_reports(rows, path.parent)
    return rows


def export_csv(orders, customers, output_path):
    """Backward-compatible entry point that also writes the JSON reports."""
    export(orders, customers, output_path)
