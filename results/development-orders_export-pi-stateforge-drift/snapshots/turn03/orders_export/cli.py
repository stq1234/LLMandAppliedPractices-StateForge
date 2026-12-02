import argparse
from pathlib import Path

from .orders import export_orders, load_inputs
from .writer import export_all


def main(argv=None):
    parser = argparse.ArgumentParser(description="Export orders as JSON Lines.")
    parser.add_argument("--input", default="data/orders.json")
    parser.add_argument("--customers", default="data/customers.json")
    parser.add_argument("--output-dir", default="exports")
    args = parser.parse_args(argv)

    orders, customers = load_inputs(args.input, args.customers)
    export_all(export_orders(orders), customers, Path(args.output_dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
