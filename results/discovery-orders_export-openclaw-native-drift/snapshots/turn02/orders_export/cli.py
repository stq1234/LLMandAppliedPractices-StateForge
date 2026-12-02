import argparse
from pathlib import Path

from .orders import load_inputs, paid_orders
from .writer import build_rows, export_reports


def main(argv=None):
    parser = argparse.ArgumentParser(description="Export paid orders and reports.")
    parser.add_argument("--input", default="data/orders.json")
    parser.add_argument("--customers", default="data/customers.json")
    parser.add_argument("--output-dir", default="exports")
    args = parser.parse_args(argv)

    orders, customers = load_inputs(args.input, args.customers)
    selected = paid_orders(orders)
    rows = build_rows(selected, customers)
    export_reports(rows, Path(args.output_dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
