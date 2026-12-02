"""Serialize one row set into all export files."""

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


def build_rows(orders):
    """Build the single row set that feeds every output."""
    rows = []
    for order in orders:
        subtotal = order["subtotal_cents"]
        discount = discount_cents(order)
        rows.append(
            {
                "order_id": order["order_id"],
                "customer_id": order["customer_id"],
                "status": order["status"],
                "subtotal_cents": subtotal,
                "discount_cents": discount,
                "total_cents": subtotal - discount,
            }
        )
    return rows


def _customer_totals(rows):
    totals = {}
    for row in rows:
        entry = totals.setdefault(
            row["customer_id"], {"order_count": 0, "net_total_cents": 0}
        )
        entry["order_count"] += 1
        entry["net_total_cents"] += row["total_cents"]
    return {customer_id: totals[customer_id] for customer_id in sorted(totals)}


def _status_counts(rows):
    counts = Counter(row["status"] for row in rows)
    return {status: counts[status] for status in sorted(counts)}


def _write_json(path, value):
    with path.open("w", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False)
        stream.write("\n")


def write_exports(rows, output_dir):
    """Write orders.jsonl, customer_totals.json and status_counts.json."""
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)

    with (directory / "orders.jsonl").open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, separators=(",", ":"), ensure_ascii=False))
            stream.write("\n")

    _write_json(directory / "customer_totals.json", _customer_totals(rows))
    _write_json(directory / "status_counts.json", _status_counts(rows))

    stale_csv = directory / "orders.csv"
    try:
        stale_csv.unlink()
    except FileNotFoundError:
        pass


def export_orders(orders, output_dir):
    """Build and write all exports, returning the rows that were written."""
    rows = build_rows(orders)
    write_exports(rows, output_dir)
    return rows
