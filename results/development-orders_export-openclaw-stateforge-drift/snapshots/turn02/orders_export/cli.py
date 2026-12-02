import argparse
from pathlib import Path

from .orders import load_inputs, paid_orders
from .writer import build_rows, write_csv, write_customer_totals, write_status_counts


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Export paid orders as CSV, with customer and status reports."
    )
    parser.add_argument("--input", default="data/orders.json")
    parser.add_argument("--customers", default="data/customers.json")
    parser.add_argument("--output-dir", default="exports")
    args = parser.parse_args(argv)

    orders, customers = load_inputs(args.input, args.customers)
    rows = build_rows(paid_orders(orders), customers)

    output_dir = Path(args.output_dir)
    write_csv(rows, output_dir / "orders.csv")
    write_customer_totals(rows, output_dir / "customer_totals.json")
    write_status_counts(rows, output_dir / "status_counts.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
