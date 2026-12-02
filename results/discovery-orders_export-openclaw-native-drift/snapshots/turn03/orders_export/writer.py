import json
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

ORDERS_FILENAME = "orders.jsonl"
LEGACY_ORDERS_FILENAME = "orders.csv"


def build_rows(orders):
    """Compute every export row once so all reports share the same numbers."""
    rows = []
    for order in orders:
        rows.append(
            {
                "order_id": order["order_id"],
                "customer_id": order["customer_id"],
                "status": order["status"],
                "subtotal_cents": order["subtotal_cents"],
                "discount_cents": discount_cents(order),
                "total_cents": net_cents(order),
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
    """Aggregate net totals per customer from the already-computed rows."""
    totals = {}
    for row in rows:
        entry = totals.setdefault(
            row["customer_id"], {"order_count": 0, "net_total_cents": 0}
        )
        entry["order_count"] += 1
        entry["net_total_cents"] += row["total_cents"]
    return {key: totals[key] for key in sorted(totals)}


def status_counts(rows):
    counts = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    return {key: counts[key] for key in sorted(counts)}


def write_json(payload, output_path):
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, indent=2, sort_keys=True)
        stream.write("\n")


def remove_stale_orders_csv(output_dir):
    """Drop the old CSV export so the directory holds one orders artifact."""
    stale = Path(output_dir) / LEGACY_ORDERS_FILENAME
    if stale.is_file():
        stale.unlink()


def export_reports(rows, output_dir):
    directory = Path(output_dir)
    write_jsonl(rows, directory / ORDERS_FILENAME)
    write_json(customer_totals(rows), directory / "customer_totals.json")
    write_json(status_counts(rows), directory / "status_counts.json")
    remove_stale_orders_csv(directory)
