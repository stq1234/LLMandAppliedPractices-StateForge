"""Command-line entry point for the stock report."""

import argparse
import json

from .aggregate import inventory_rows
from .inputs import load_json_rows, load_movements
from .reports import low_stock_rows, warehouse_totals
from .writer import write_reports


def build_parser():
    parser = argparse.ArgumentParser(
        prog="stock_report",
        description="Aggregate warehouse stock movements into inventory reports.",
    )
    parser.add_argument("--products", required=True, help="products JSON file")
    parser.add_argument("--warehouses", required=True, help="warehouses JSON file")
    parser.add_argument(
        "--movements", required=True, help="movements JSON Lines file"
    )
    parser.add_argument(
        "--output-dir", required=True, help="directory for the report files"
    )
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        products = load_json_rows(args.products, "products")
        warehouses = load_json_rows(args.warehouses, "warehouses")
        movements = load_movements(args.movements)
        rows = inventory_rows(products, warehouses, movements)
        low_stock = low_stock_rows(rows, products)
        totals = warehouse_totals(rows)
        write_reports(args.output_dir, rows, low_stock, totals)
    except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
        parser.exit(2, "stock_report: error: {}\n".format(error))
    return 0
