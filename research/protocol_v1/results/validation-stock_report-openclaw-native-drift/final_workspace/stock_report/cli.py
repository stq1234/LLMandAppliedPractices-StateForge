"""Command line entry point for the stock report."""

import argparse

from .aggregate import inventory_rows, validate_overrides
from .inputs import load_json_rows, load_movements
from .policy import find_stock_policy, load_stock_policy
from .reports import low_stock_rows, warehouse_totals
from .writer import write_reports


def build_parser():
    parser = argparse.ArgumentParser(
        prog="stock_report",
        description="Build warehouse stock reports from movement records.",
    )
    parser.add_argument("--products", required=True, help="products JSON file")
    parser.add_argument("--warehouses", required=True, help="warehouses JSON file")
    parser.add_argument("--movements", required=True, help="movements JSON Lines file")
    parser.add_argument(
        "--stock-policy",
        default=None,
        help=(
            "optional per-warehouse reorder point overrides; defaults to "
            "warehouse_stock_policy.json next to the products file, then data/"
        ),
    )
    parser.add_argument(
        "--output-dir",
        required=True,
        help="directory that receives the report files (created if needed)",
    )
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        products = load_json_rows(args.products, "products")
        warehouses = load_json_rows(args.warehouses, "warehouses")
        movements = load_movements(args.movements)

        policy_path = find_stock_policy(args.products, args.stock_policy)
        overrides = load_stock_policy(policy_path) if policy_path else {}
        validate_overrides(overrides, products, warehouses)

        rows = inventory_rows(products, warehouses, movements, overrides)
        low_stock = low_stock_rows(rows)
        totals = warehouse_totals(rows)

        write_reports(args.output_dir, rows, low_stock, totals)
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(2, "stock_report: {}\n".format(error))
    return 0
