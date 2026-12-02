import argparse
from pathlib import Path

from .orders import load_inputs, paid_orders
from .reports import write_reports
from .writer import build_rows, write_csv


def main(argv=None):
    parser = argparse.ArgumentParser(description="Export paid orders as CSV and reports.")
    parser.add_argument("--input", default="data/orders.json")
    parser.add_argument("--customers", default="data/customers.json")
    parser.add_argument("--output-dir", default="exports")
    args = parser.parse_args(argv)

    orders, customers = load_inputs(args.input, args.customers)
    selected = paid_orders(orders)

    # Build the rows once so the CSV and both reports share identical values.
    rows = build_rows(selected, customers)
    output_dir = Path(args.output_dir)
    write_csv(rows, output_dir / "orders.csv")
    write_reports(rows, output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
