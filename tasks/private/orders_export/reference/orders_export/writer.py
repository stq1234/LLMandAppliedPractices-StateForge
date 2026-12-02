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


def make_rows(orders):
    rows = []
    for order in orders:
        rows.append(
            {
                "order_id": order["order_id"],
                "customer_id": order["customer_id"],
                "status": order["status"],
                "subtotal_cents": order["subtotal_cents"],
                "discount_cents": discount_cents(order),
                "total_cents": net_cents(order),
            }
        )
    return rows


def write_exports(rows, output_dir):
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    old_csv = directory / "orders.csv"
    if old_csv.exists():
        old_csv.unlink()

    with (directory / "orders.jsonl").open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, sort_keys=True) + "\n")

    customer_totals = {}
    status_counts = {}
    for row in rows:
        customer = customer_totals.setdefault(
            row["customer_id"], {"order_count": 0, "net_total_cents": 0}
        )
        customer["order_count"] += 1
        customer["net_total_cents"] += row["total_cents"]
        status_counts[row["status"]] = status_counts.get(row["status"], 0) + 1

    with (directory / "customer_totals.json").open(
        "w", encoding="utf-8"
    ) as stream:
        json.dump(customer_totals, stream, indent=2, sort_keys=True)
        stream.write("\n")
    with (directory / "status_counts.json").open(
        "w", encoding="utf-8"
    ) as stream:
        json.dump(status_counts, stream, indent=2, sort_keys=True)
        stream.write("\n")
