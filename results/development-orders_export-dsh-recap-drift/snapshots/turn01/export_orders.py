#!/usr/bin/env python3
"""Export paid orders to exports/orders.csv."""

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


def export_orders(output_dir: Path, orders_path: Path, customers_path: Path) -> Path:
    orders = load_json(orders_path)
    customers = load_customers(customers_path)

    paid_orders = [order for order in orders if order.get("status") == "paid"]

    # Python's sort is stable, so equal created_at values keep input order.
    paid_orders.sort(key=lambda order: order["created_at"], reverse=True)

    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "orders.csv"

    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()

        for order in paid_orders:
            customer_id = str(order["customer_id"])
            customer = customers[customer_id]

            subtotal_cents = int(order["subtotal_cents"])
            discount_bps = int(customer["discount_bps"])
            discount_cents = (subtotal_cents * discount_bps + 5000) // 10000
            total_cents = subtotal_cents - discount_cents

            writer.writerow(
                {
                    "order_id": order["order_id"],
                    "customer_id": order["customer_id"],
                    "status": order["status"],
                    "subtotal_cents": subtotal_cents,
                    "discount_cents": discount_cents,
                    "total_cents": total_cents,
                }
            )

    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Export paid orders to CSV.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("exports"),
        help="Directory for orders.csv (created if needed).",
    )
    args = parser.parse_args()

    export_orders(
        output_dir=args.output_dir,
        orders_path=Path("data/orders.json"),
        customers_path=Path("data/customers.json"),
    )


if __name__ == "__main__":
    main()
