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


def build_rows(orders, customers=None):
    """Build rows for every order, oldest first, using the order's rate."""
    ordered = sorted(orders, key=lambda order: order["created_at"])

    rows = []
    for order in ordered:
        subtotal_cents = int(order["subtotal_cents"])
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


def write_json(path, data):
    with Path(path).open("w", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, sort_keys=True)
        stream.write("\n")


def write_jsonl(path, rows):
    with Path(path).open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")


def write_reports(rows, directory):
    customer_totals = {}
    status_counts = {}
    for row in rows:
        customer_id = str(row["customer_id"])
        aggregate = customer_totals.setdefault(
            customer_id, {"order_count": 0, "net_total_cents": 0}
        )
        aggregate["order_count"] += 1
        aggregate["net_total_cents"] += row["total_cents"]
        status_counts[row["status"]] = status_counts.get(row["status"], 0) + 1

    write_json(Path(directory) / "customer_totals.json", customer_totals)
    write_json(Path(directory) / "status_counts.json", status_counts)


def remove_stale_csv(directory):
    """Remove the obsolete CSV export left by an earlier run."""
    stale = Path(directory) / "orders.csv"
    if stale.is_file() or stale.is_symlink():
        stale.unlink()


def export_jsonl(orders, output_path, customers=None):
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    remove_stale_csv(path.parent)

    rows = build_rows(orders)
    write_jsonl(path, rows)
    write_reports(rows, path.parent)
    return path
