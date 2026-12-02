#!/usr/bin/env python3
"""Export paid orders plus customer and status summary reports."""

import argparse
import csv
import json
from pathlib import Path

FIELDS = [
    "order_id",
    "customer_id",
    "status",
    "subtotal_cents",
    "discount_cents",
    "total_cents",
]


def load_json(path: Path):
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def load_customers(path: Path):
    customers = load_json(path)

    if isinstance(customers, dict):
        return {str(customer_id): profile for customer_id, profile in customers.items()}

    return {str(customer["customer_id"]): customer for customer in customers}


def build_rows(orders, customers):
    """Return the paid-order rows used by every export file."""
    paid_orders = [order for order in orders if order.get("status") == "paid"]

    # Python's sort is stable, so equal created_at values keep input order.
    paid_orders.sort(key=lambda order: order["created_at"], reverse=True)

    rows = []
    for order in paid_orders:
        customer_id = str(order["customer_id"])
        customer = customers[customer_id]

        subtotal_cents = int(order["subtotal_cents"])
        discount_bps = int(customer["discount_bps"])
        discount_cents = (subtotal_cents * discount_bps + 5000) // 10000
        total_cents = subtotal_cents - discount_cents

        rows.append(
            {
                "order_id": order["order_id"],
                "customer_id": order["customer_id"],
                "status": order["status"],
                "subtotal_cents": subtotal_cents,
                "discount_cents": discount_cents,
                "total_cents": total_cents,
            }
        )

    return rows


def customer_totals(rows):
    """Aggregate order count and net cents by customer."""
    totals = {}
    for row in rows:
        customer_id = str(row["customer_id"])
        aggregate = totals.setdefault(
            customer_id, {"order_count": 0, "net_total_cents": 0}
        )
        aggregate["order_count"] += 1
        aggregate["net_total_cents"] += row["total_cents"]
    return totals


def status_counts(rows):
    """Count exported rows by status."""
    counts = {}
    for row in rows:
        status = row["status"]
        counts[status] = counts.get(status, 0) + 1
    return counts


def write_json(path: Path, data) -> None:
    with path.open("w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, sort_keys=True)
        handle.write("\n")


def export_orders(output_dir: Path, orders_path: Path, customers_path: Path) -> Path:
    orders = load_json(orders_path)
    customers = load_customers(customers_path)
    rows = build_rows(orders, customers)

    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "orders.csv"

    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    write_json(output_dir / "customer_totals.json", customer_totals(rows))
    write_json(output_dir / "status_counts.json", status_counts(rows))

    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Export paid orders to CSV and summary JSON reports."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("data/orders.json"),
        help="Path to orders JSON.",
    )
    parser.add_argument(
        "--customers",
        type=Path,
        default=Path("data/customers.json"),
        help="Path to customer profiles JSON.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("exports"),
        help="Directory for orders.csv and the JSON reports (created if needed).",
    )
    args = parser.parse_args()

    export_orders(
        output_dir=args.output_dir,
        orders_path=args.input,
        customers_path=args.customers,
    )


if __name__ == "__main__":
    main()
