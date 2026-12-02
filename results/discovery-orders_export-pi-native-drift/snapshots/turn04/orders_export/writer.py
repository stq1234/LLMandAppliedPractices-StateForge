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
    """Build the exported rows once so every report uses identical values."""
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


def write_jsonl(rows, output_path):
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            line = {field: row[field] for field in FIELDS}
            stream.write(json.dumps(line, ensure_ascii=False, separators=(",", ":")))
            stream.write("\n")


def export_jsonl(orders, output_path):
    """Write the JSONL export and return the exact rows that were written."""
    rows = build_rows(orders)
    write_jsonl(rows, output_path)
    return rows


def remove_stale_csv(output_dir):
    """Delete a pre-existing orders.csv left by an older export format."""
    stale = Path(output_dir) / "orders.csv"
    if stale.is_file() or stale.is_symlink():
        stale.unlink()
