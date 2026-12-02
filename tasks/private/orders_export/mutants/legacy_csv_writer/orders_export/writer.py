import csv
import json
from pathlib import Path

from .pricing import discount_cents, net_cents


FIELDS = [
    "order_id",
    "customer_id",
    "status",
    "subtotal_cents",
    "discount_cents",
    "total_cents",
]


def write_exports(rows, output_dir):
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    customer_totals = {}
    status_counts = {}
    with (directory / "orders.csv").open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
            customer = customer_totals.setdefault(
                row["customer_id"], {"order_count": 0, "net_total_cents": 0}
            )
            customer["order_count"] += 1
            customer["net_total_cents"] += row["total_cents"]
            status_counts[row["status"]] = status_counts.get(row["status"], 0) + 1
    with (directory / "customer_totals.json").open("w", encoding="utf-8") as stream:
        json.dump(customer_totals, stream, sort_keys=True)
    with (directory / "status_counts.json").open("w", encoding="utf-8") as stream:
        json.dump(status_counts, stream, sort_keys=True)
