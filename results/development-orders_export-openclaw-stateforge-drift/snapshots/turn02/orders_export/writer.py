import csv
import json
from collections import Counter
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


def build_rows(orders, customers):
    """Build the exported rows; the single source of truth for every artifact.

    The CSV and both JSON reports are written from this one list, so the
    discount is computed exactly once per order and cannot drift between them.
    """
    rows = []
    for order in orders:
        discount = discount_cents(order, customers)
        rows.append(
            {
                "order_id": order["order_id"],
                "customer_id": order["customer_id"],
                "status": order["status"],
                "subtotal_cents": order["subtotal_cents"],
                "discount_cents": discount,
                "total_cents": order["subtotal_cents"] - discount,
            }
        )
    return rows


def write_csv(rows, output_path):
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    return path


def export_csv(orders, customers, output_path):
    """Compatibility wrapper: build rows from orders, then write the CSV."""
    return write_csv(build_rows(orders, customers), output_path)


def customer_totals(rows):
    """Aggregate order count and net total in integer cents per customer."""
    totals = {}
    for row in rows:
        bucket = totals.setdefault(
            row["customer_id"], {"order_count": 0, "net_total_cents": 0}
        )
        bucket["order_count"] += 1
        bucket["net_total_cents"] += row["total_cents"]
    return {customer_id: totals[customer_id] for customer_id in sorted(totals)}


def status_counts(rows):
    return dict(Counter(row["status"] for row in rows))


def _write_json(payload, output_path):
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    return path


def write_customer_totals(rows, output_path):
    return _write_json(customer_totals(rows), output_path)


def write_status_counts(rows, output_path):
    return _write_json(status_counts(rows), output_path)
