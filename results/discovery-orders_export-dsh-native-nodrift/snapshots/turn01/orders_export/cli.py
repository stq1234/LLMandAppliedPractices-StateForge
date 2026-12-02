"""Command-line entry point for the order export."""

import argparse

from .orders import load_orders, ordered_orders
from .writer import export_orders


def build_parser():
    parser = argparse.ArgumentParser(description="Export orders as JSON files.")
    parser.add_argument("--input", default="data/orders.json")
    parser.add_argument("--output-dir", default="exports")
    # Kept for compatibility with the old interface; discounts now come from
    # each order's own discount_bps, so no customer profile is needed.
    parser.add_argument("--customers", default=None, help=argparse.SUPPRESS)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    orders = load_orders(args.input)
    export_orders(ordered_orders(orders), args.output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
