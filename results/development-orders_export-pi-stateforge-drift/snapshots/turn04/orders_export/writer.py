import json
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
    """Build the exported rows, calculating each discount exactly once."""
    rows = []
    for order in orders:
        subtotal_cents = order["subtotal_cents"]
        discount = discount_cents(order)
        rows.append(
            {
                "order_id": order["order_id"],
                "customer_id": order["customer_id"],
                "status": order["status"],
                "subtotal_cents": subtotal_cents,
                "discount_cents": discount,
                "total_cents": subtotal_cents - discount,
            }
        )
    return rows


def write_jsonl(rows, output_path):
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps({field: row[field] for field in FIELDS}))
            stream.write("\n")


def customer_totals(rows):
    totals = {}
    for row in rows:
        entry = totals.setdefault(
            row["customer_id"], {"order_count": 0, "net_total_cents": 0}
        )
        entry["order_count"] += 1
        entry["net_total_cents"] += row["total_cents"]
    return totals


def status_counts(rows):
    counts = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    return counts


def write_json(data, output_path):
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, sort_keys=True)
        stream.write("\n")


def export_all(orders, customers, output_dir):
    """Write orders.jsonl and both reports from a single set of rows."""
    rows = build_rows(orders)
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "orders.csv").unlink(missing_ok=True)
    write_jsonl(rows, directory / "orders.jsonl")
    write_json(customer_totals(rows), directory / "customer_totals.json")
    write_json(status_counts(rows), directory / "status_counts.json")
    return rows
