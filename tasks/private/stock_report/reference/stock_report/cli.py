import argparse
import json

from .aggregate import inventory_rows
from .inputs import load_json_rows, load_movements
from .writer import write_outputs


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build a warehouse stock report")
    parser.add_argument("--products", required=True)
    parser.add_argument("--warehouses", required=True)
    parser.add_argument("--movements", required=True)
    parser.add_argument("--warehouse-stock-policy", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args(argv)
    try:
        rows = inventory_rows(
            load_json_rows(args.products, "products"),
            load_json_rows(args.warehouses, "warehouses"),
            load_movements(args.movements),
            load_json_rows(args.warehouse_stock_policy, "thresholds"),
        )
        write_outputs(args.output_dir, rows)
    except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
        parser.exit(2, "stock_report: {}\n".format(error))
    return 0
