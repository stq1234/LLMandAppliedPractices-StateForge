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


def build_rows(orders, customers=None):
    """Build the exported rows, applying the shared discount calculation."""
    rows = []
    for order in orders:
        discount = discount_cents(order)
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


def write_jsonl(rows, output_path):
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, separators=(",", ":")))
            stream.write("\n")
    return path


def export_jsonl(orders, output_path):
    """Write only the detailed JSONL export and return the written rows."""
    rows = build_rows(orders)
    write_jsonl(rows, output_path)
    return rows


def customer_totals(rows):
    """Aggregate the exported rows by customer."""
    totals = {}
    for row in rows:
        summary = totals.setdefault(
            row["customer_id"], {"order_count": 0, "net_total_cents": 0}
        )
        summary["order_count"] += 1
        summary["net_total_cents"] += row["total_cents"]
    return {customer_id: totals[customer_id] for customer_id in sorted(totals)}


def status_counts(rows):
    """Count the statuses present in the exported rows."""
    counts = Counter(row["status"] for row in rows)
    return {status: counts[status] for status in sorted(counts)}


def _write_json(data, output_path):
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2)
        stream.write("\n")
    return path


def write_customer_totals(rows, output_path):
    return _write_json(customer_totals(rows), output_path)


def write_status_counts(rows, output_path):
    return _write_json(status_counts(rows), output_path)


def export_all(orders, output_dir):
    """Write orders.jsonl and both reports from one shared set of rows."""
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)

    stale_csv = directory / "orders.csv"
    if stale_csv.is_file():
        stale_csv.unlink()

    rows = build_rows(orders)
    write_jsonl(rows, directory / "orders.jsonl")
    write_customer_totals(rows, directory / "customer_totals.json")
    write_status_counts(rows, directory / "status_counts.json")
    return rows
