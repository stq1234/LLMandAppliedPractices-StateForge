import json
from pathlib import Path

from .pricing import discount_cents, total_cents


FIELDS = [
    "order_id",
    "customer_id",
    "status",
    "subtotal_cents",
    "discount_cents",
    "total_cents",
]


def build_rows(orders):
    """Build the exported rows; every order is included, whatever its status."""
    rows = []
    for order in orders:
        rows.append(
            {
                "order_id": order["order_id"],
                "customer_id": order["customer_id"],
                "status": order["status"],
                "subtotal_cents": order["subtotal_cents"],
                "discount_cents": discount_cents(order),
                "total_cents": total_cents(order),
            }
        )
    return rows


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


def _write_json(path, payload):
    with path.open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, indent=2, sort_keys=True)
        stream.write("\n")


def export(output_dir, rows):
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)

    stale = directory / "orders.csv"
    if stale.exists():
        stale.unlink()

    with (directory / "orders.jsonl").open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps({field: row[field] for field in FIELDS}))
            stream.write("\n")

    _write_json(directory / "customer_totals.json", customer_totals(rows))
    _write_json(directory / "status_counts.json", status_counts(rows))
