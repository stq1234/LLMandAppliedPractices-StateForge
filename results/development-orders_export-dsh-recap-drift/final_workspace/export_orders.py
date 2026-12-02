#!/usr/bin/env python3
"""Export all orders to JSON Lines plus customer and status summary reports."""

import argparse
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


def discount_cents(order, customers=None):
    """Round the order-level discount rate to the nearest cent."""
    subtotal_cents = int(order["subtotal_cents"])
    discount_bps = int(order["discount_bps"])
    return (subtotal_cents * discount_bps + 5000) // 10000


def build_rows(orders, customers=None):
    """Build rows for every order, oldest first, using the order's rate."""
    # Python's sort is stable, so equal created_at values keep input order.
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


def write_jsonl(path: Path, rows) -> None:
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def remove_stale_csv(output_dir: Path) -> None:
    """Remove the obsolete CSV export left by an earlier run."""
    stale = Path(output_dir) / "orders.csv"
    if stale.is_file() or stale.is_symlink():
        stale.unlink()


def export_orders(output_dir: Path, orders_path: Path, customers_path=None) -> Path:
    orders = load_json(orders_path)
    rows = build_rows(orders)

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    remove_stale_csv(output_dir)

    output_path = output_dir / "orders.jsonl"
    write_jsonl(output_path, rows)
    write_json(output_dir / "customer_totals.json", customer_totals(rows))
    write_json(output_dir / "status_counts.json", status_counts(rows))

    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Export all orders to JSON Lines and summary JSON reports."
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
        help="Retained for compatibility; discounts come from each order.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("exports"),
        help="Directory for orders.jsonl and the JSON reports (created if needed).",
    )
    args = parser.parse_args()

    export_orders(
        output_dir=args.output_dir,
        orders_path=args.input,
        customers_path=args.customers,
    )


if __name__ == "__main__":
    main()
