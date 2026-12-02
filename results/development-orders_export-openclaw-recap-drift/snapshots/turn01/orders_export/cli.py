"""Command-line entry point for the paid-orders CSV export."""

import argparse
import sys
from pathlib import Path

from .orders import load_inputs, paid_orders
from .writer import export_csv


def build_parser():
    parser = argparse.ArgumentParser(
        description="Export paid orders to a CSV file with discounts applied.",
    )
    parser.add_argument(
        "--input",
        default="data/orders.json",
        help="orders JSON file (default: data/orders.json)",
    )
    parser.add_argument(
        "--customers",
        default="data/customers.json",
        help="customers JSON file (default: data/customers.json)",
    )
    parser.add_argument(
        "--output-dir",
        default="exports",
        help="directory for orders.csv, created when missing (default: exports)",
    )
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        orders, customers = load_inputs(args.input, args.customers)
        selected = paid_orders(orders)
        destination = export_csv(
            selected, customers, Path(args.output_dir) / "orders.csv"
        )
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    print(f"wrote {destination} ({len(selected)} paid order(s))")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
