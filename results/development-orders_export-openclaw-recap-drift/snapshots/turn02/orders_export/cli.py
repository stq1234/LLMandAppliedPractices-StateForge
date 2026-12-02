"""Command-line entry point for the paid-orders export and its reports."""

import argparse
import sys
from pathlib import Path

from .orders import load_inputs, paid_orders
from .reports import customer_totals, export_reports, status_counts
from .writer import build_rows, export_csv_rows


def build_parser():
    parser = argparse.ArgumentParser(
        description=(
            "Export paid orders to CSV plus customer and status reports."
        ),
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
        help=(
            "directory for orders.csv, customer_totals.json and "
            "status_counts.json, created when missing (default: exports)"
        ),
    )
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        orders, customers = load_inputs(args.input, args.customers)
        selected = paid_orders(orders)
        # One row build feeds every output: no chance of drift between files.
        rows = build_rows(selected, customers)
        output_dir = Path(args.output_dir)
        csv_path = export_csv_rows(rows, output_dir / "orders.csv")
        totals_path, counts_path = export_reports(rows, output_dir)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    print(f"wrote {csv_path} ({len(rows)} paid order(s))")
    print(f"wrote {totals_path} ({len(customer_totals(rows))} customer(s))")
    print(f"wrote {counts_path} ({len(status_counts(rows))} status(es))")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
