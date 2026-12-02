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

# Superseded by orders.jsonl; removed from the output directory if present.
STALE_OUTPUTS = ["orders.csv"]


def build_rows(orders):
    """Compute the exported row for every order, once.

    The JSONL and both downstream reports are all derived from this single
    result, so they cannot disagree about which rows or discounts are used.
    """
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


def export_jsonl(rows, output_path):
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            # Keys are emitted in FIELDS order; one compact object per line.
            stream.write(json.dumps({field: row[field] for field in FIELDS}))
            stream.write("\n")


def remove_stale_outputs(output_dir):
    directory = Path(output_dir)
    for name in STALE_OUTPUTS:
        stale = directory / name
        if stale.is_file():
            stale.unlink()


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


def _write_json(payload, output_path):
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, indent=2, sort_keys=True)
        stream.write("\n")


def export_reports(rows, output_dir):
    directory = Path(output_dir)
    _write_json(customer_totals(rows), directory / "customer_totals.json")
    _write_json(status_counts(rows), directory / "status_counts.json")
