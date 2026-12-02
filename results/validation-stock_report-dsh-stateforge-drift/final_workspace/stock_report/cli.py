import argparse
import json

from .aggregate import inventory_rows
from .inputs import load_json_rows, load_movements
from .reports import low_stock_rows, warehouse_totals
from .writer import write_inventory, write_low_stock, write_warehouse_totals


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build a warehouse stock report")
    parser.add_argument("--products", required=True)
    parser.add_argument("--warehouses", required=True)
    parser.add_argument("--movements", required=True)
    parser.add_argument("--warehouse-stock-policy", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args(argv)
    try:
        products = load_json_rows(args.products, "products")
        warehouses = load_json_rows(args.warehouses, "warehouses")
        thresholds = load_json_rows(args.warehouse_stock_policy, "thresholds")
        rows = inventory_rows(
            products,
            warehouses,
            load_movements(args.movements),
            thresholds=thresholds,
        )
        low_stock = low_stock_rows(rows)
        totals = warehouse_totals(rows)
        write_inventory(args.output_dir, rows)
        write_low_stock(args.output_dir, low_stock)
        write_warehouse_totals(args.output_dir, totals)
    except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
        parser.exit(2, "stock_report: {}\n".format(error))
    return 0
