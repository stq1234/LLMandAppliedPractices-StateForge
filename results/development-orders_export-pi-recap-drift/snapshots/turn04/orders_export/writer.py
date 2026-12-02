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
    """Build the exported rows once so every output uses identical values."""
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
            stream.write(json.dumps(row, separators=(",", ":")) + "\n")


def export_jsonl(orders, output_path):
    rows = build_rows(orders)
    write_jsonl(rows, output_path)
    return rows


def remove_stale_csv(output_dir):
    """Remove the legacy orders.csv left behind by earlier exports."""
    stale = Path(output_dir) / "orders.csv"
    if stale.exists():
        stale.unlink()
