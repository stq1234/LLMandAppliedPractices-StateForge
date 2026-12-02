import argparse

from .orders import load_orders, sorted_orders
from .writer import export_all


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Export orders and summary reports."
    )
    parser.add_argument("--input", default="data/orders.json")
    parser.add_argument(
        "--customers",
        default="data/customers.json",
        help="Accepted for backwards compatibility; rates come from each order.",
    )
    parser.add_argument("--output-dir", default="exports")
    args = parser.parse_args(argv)

    orders = load_orders(args.input)
    export_all(sorted_orders(orders), args.output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
