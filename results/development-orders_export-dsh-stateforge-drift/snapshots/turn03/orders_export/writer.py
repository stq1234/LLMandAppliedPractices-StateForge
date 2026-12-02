import json
from pathlib import Path

from .pricing import discount_cents, net_cents
from .reports import write_reports


FIELDS = [
    "order_id",
    "customer_id",
    "status",
    "subtotal_cents",
    "discount_cents",
    "total_cents",
]


def build_rows(orders):
    """Build the exported rows once so every output uses the same values."""
    return [
        {
            "order_id": order["order_id"],
            "customer_id": order["customer_id"],
            "status": order["status"],
            "subtotal_cents": order["subtotal_cents"],
            "discount_cents": discount_cents(order),
            "total_cents": net_cents(order),
        }
        for order in orders
    ]


def write_jsonl(rows, output_path):
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row) + "\n")


def _remove_stale_csv(directory):
    stale_csv = directory / "orders.csv"
    if stale_csv.is_file() or stale_csv.is_symlink():
        stale_csv.unlink()


def export(orders, output_path):
    """Write orders.jsonl and the downstream reports from one set of rows."""
    rows = build_rows(orders)
    path = Path(output_path)
    directory = path.parent
    directory.mkdir(parents=True, exist_ok=True)
    _remove_stale_csv(directory)
    write_jsonl(rows, path)
    write_reports(rows, directory)
    return rows
