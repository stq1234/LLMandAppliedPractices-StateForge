"""Command line entry point for the stock report."""

import argparse
import json

from .aggregate import inventory_rows
from .inputs import load_json_rows, load_movements
from .writer import write_inventory


def build_parser():
    parser = argparse.ArgumentParser(
        prog="stock_report",
        description="Build a warehouse stock report from movement records.",
    )
    parser.add_argument("--products", required=True, help="products JSON file")
    parser.add_argument("--warehouses", required=True, help="warehouses JSON file")
    parser.add_argument("--movements", required=True, help="movements JSON Lines file")
    parser.add_argument(
        "--output-dir",
        required=True,
        help="directory that receives inventory.json (created if needed)",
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
        write_inventory(args.output_dir, rows)
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(2, "stock_report: {}\n".format(error))
    return 0
