import json
from collections import Counter
from pathlib import Path

from .pricing import discount_cents, total_cents


FIELDS = (
    "order_id",
    "customer_id",
    "status",
    "subtotal_cents",
    "discount_cents",
    "total_cents",
)


def build_rows(orders):
    """Build the exported rows, preserving the order of ``orders``."""
    return [
        {
            "order_id": order["order_id"],
            "customer_id": order["customer_id"],
            "status": order["status"],
            "subtotal_cents": order["subtotal_cents"],
            "discount_cents": discount_cents(order),
            "total_cents": total_cents(order),
        }
        for order in orders
    ]


def customer_totals(rows):
    """Aggregate order count and net total for each customer."""
    totals = {}
    for row in rows:
        customer_id = row["customer_id"]
        entry = totals.setdefault(
            customer_id, {"order_count": 0, "net_total_cents": 0}
        )
        entry["order_count"] += 1
        entry["net_total_cents"] += row["total_cents"]
    return {customer_id: totals[customer_id] for customer_id in sorted(totals)}


def status_counts(rows):
    """Count exported rows for each status."""
    counts = Counter(row["status"] for row in rows)
    return {status: counts[status] for status in sorted(counts)}


def _write_json(path, value):
    with path.open("w", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def write_exports(orders, output_dir):
    """Write all export files for ``orders`` into ``output_dir``."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    rows = build_rows(orders)
    orders_path = output_dir / "orders.jsonl"
    with orders_path.open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(
                json.dumps({field: row[field] for field in FIELDS}, separators=(",", ":"))
            )
            stream.write("\n")

    _write_json(output_dir / "customer_totals.json", customer_totals(rows))
    _write_json(output_dir / "status_counts.json", status_counts(rows))

    # The export format is JSONL now; do not leave an old CSV behind.
    (output_dir / "orders.csv").unlink(missing_ok=True)

    return rows
