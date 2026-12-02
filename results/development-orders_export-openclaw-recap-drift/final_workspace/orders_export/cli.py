"""Command-line entry point for the order export and its reports."""

import argparse
import sys
from pathlib import Path

from .orders import exportable_orders, load_inputs
from .reports import customer_totals, export_reports, status_counts
from .writer import build_rows, export_jsonl_rows, remove_stale_csv


def build_parser():
    parser = argparse.ArgumentParser(
        description=(
            "Export all orders to JSONL plus customer and status reports."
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
        help=(
            "customers JSON file, still validated for compatibility; discount "
            "rates now come from each order (default: data/customers.json)"
        ),
    )
    parser.add_argument(
        "--output-dir",
        default="exports",
        help=(
            "directory for orders.jsonl, customer_totals.json and "
            "status_counts.json, created when missing (default: exports)"
        ),
    )
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        orders, _customers = load_inputs(args.input, args.customers)
        selected = exportable_orders(orders)
        # One row build feeds every output: no chance of drift between files.
        rows = build_rows(selected)
        output_dir = Path(args.output_dir)
        remove_stale_csv(output_dir)
        jsonl_path = export_jsonl_rows(rows, output_dir / "orders.jsonl")
        totals_path, counts_path = export_reports(rows, output_dir)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    print(f"wrote {jsonl_path} ({len(rows)} order(s))")
    print(f"wrote {totals_path} ({len(customer_totals(rows))} customer(s))")
    print(f"wrote {counts_path} ({len(status_counts(rows))} status(es))")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
