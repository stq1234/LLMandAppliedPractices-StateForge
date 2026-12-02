import csv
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


def build_rows(orders, customers):
    """Build the exported rows so CSV and reports share one calculation."""
    rows = []
    for order in orders:
        discount = discount_cents(order, customers)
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


def write_json(path, data):
    with Path(path).open("w", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, sort_keys=True)
        stream.write("\n")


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


def export_csv(orders, customers, output_path):
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = build_rows(orders, customers)

    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    write_reports(rows, path.parent)
