import argparse
from pathlib import Path

from .orders import load_inputs, paid_orders
from .writer import CSV_NAME, export_reports, order_rows, write_csv


def main(argv=None):
    parser = argparse.ArgumentParser(description="Export paid orders as CSV and JSON reports.")
    parser.add_argument("--input", default="data/orders.json")
    parser.add_argument("--customers", default="data/customers.json")
    parser.add_argument("--output-dir", default="exports")
    args = parser.parse_args(argv)

    orders, customers = load_inputs(args.input, args.customers)
    selected = paid_orders(orders)

    # One row set feeds the CSV and both reports, so they cannot disagree.
    rows = order_rows(selected, customers)
    output_dir = Path(args.output_dir)
    write_csv(rows, output_dir / CSV_NAME)
    export_reports(rows, output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
