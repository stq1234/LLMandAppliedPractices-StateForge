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


def _write_json(path, value):
    with path.open("w", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")


def _build_rows(orders):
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


def export_jsonl(orders, output_path):
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    stale_csv = path.parent / "orders.csv"
    if stale_csv.exists():
        stale_csv.unlink()

    rows = _build_rows(orders)

    with path.open("w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, separators=(",", ":")))
            stream.write("\n")

    customer_totals = {}
    status_counts = {}
    for row in rows:
        totals = customer_totals.setdefault(
            row["customer_id"], {"order_count": 0, "net_total_cents": 0}
        )
        totals["order_count"] += 1
        totals["net_total_cents"] += row["total_cents"]
        status_counts[row["status"]] = status_counts.get(row["status"], 0) + 1

    _write_json(path.parent / "customer_totals.json", customer_totals)
    _write_json(path.parent / "status_counts.json", status_counts)
