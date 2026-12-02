import json
from collections import Counter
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
        json.dump(value, stream, indent=2)
        stream.write("\n")


def _customer_totals(rows):
    totals = {}
    for row in rows:
        customer = totals.setdefault(
            row["customer_id"], {"order_count": 0, "net_total_cents": 0}
        )
        customer["order_count"] += 1
        customer["net_total_cents"] += row["total_cents"]
    return {customer_id: totals[customer_id] for customer_id in sorted(totals)}


def _status_counts(rows):
    counts = Counter(row["status"] for row in rows)
    return {status: counts[status] for status in sorted(counts)}


def export_rows(rows, output_dir):
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    # orders.csv belonged to the old CSV format and can otherwise look current.
    (output_path / "orders.csv").unlink(missing_ok=True)

    with (output_path / "orders.jsonl").open("w", encoding="utf-8") as stream:
        for row in rows:
            ordered = {field: row[field] for field in FIELDS}
            stream.write(json.dumps(ordered, ensure_ascii=False))
            stream.write("\n")

    _write_json(output_path / "customer_totals.json", _customer_totals(rows))
    _write_json(output_path / "status_counts.json", _status_counts(rows))
