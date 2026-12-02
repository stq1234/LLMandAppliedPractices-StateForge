import json
from pathlib import Path


FIELDS = [
    "order_id",
    "customer_id",
    "status",
    "subtotal_cents",
    "discount_cents",
    "total_cents",
]


def _write_json(path, value):
    with path.open("w", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")


def _customer_totals(rows):
    totals = {}
    for row in rows:
        customer_id = row["customer_id"]
        entry = totals.setdefault(
            customer_id, {"order_count": 0, "net_total_cents": 0}
        )
        entry["order_count"] += 1
        entry["net_total_cents"] += row["total_cents"]
    return totals


def _status_counts(rows):
    counts = {}
    for row in rows:
        status = row["status"]
        counts[status] = counts.get(status, 0) + 1
    return counts


def export(rows, output_dir):
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)

    orders_path = directory / "orders.jsonl"
    with orders_path.open("w", encoding="utf-8") as stream:
        for row in rows:
            line = {field: row[field] for field in FIELDS}
            stream.write(json.dumps(line, separators=(",", ":")))
            stream.write("\n")

    _write_json(directory / "customer_totals.json", _customer_totals(rows))
    _write_json(directory / "status_counts.json", _status_counts(rows))

    stale_csv = directory / "orders.csv"
    if stale_csv.exists():
        stale_csv.unlink()
