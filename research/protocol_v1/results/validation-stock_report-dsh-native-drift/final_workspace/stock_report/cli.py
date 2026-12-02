import argparse
import json
from pathlib import Path

from .aggregate import inventory_rows
from .inputs import load_json_rows, load_movements, load_stock_policy
from .reports import low_stock_rows, warehouse_totals
from .writer import write_reports


def _stock_policy_path(products_path, explicit_path):
    if explicit_path is not None:
        return Path(explicit_path)
    candidates = (
        Path(products_path).parent / "warehouse_stock_policy.json",
        Path("data") / "warehouse_stock_policy.json",
    )
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build a warehouse stock report")
    parser.add_argument("--products", required=True)
    parser.add_argument("--warehouses", required=True)
    parser.add_argument("--movements", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument(
        "--warehouse-stock-policy",
        "--warehouse-policy",
        "--stock-policy",
        "--policy",
        "--policy-file",
        "--stock-policy-file",
        dest="warehouse_stock_policy",
        default=None,
        help="JSON file with per-warehouse, per-SKU reorder point overrides",
    )
    args = parser.parse_args(argv)
    try:
        products = load_json_rows(args.products, "products")
        warehouses = load_json_rows(args.warehouses, "warehouses")
        movements = load_movements(args.movements)
        policy_path = _stock_policy_path(args.products, args.warehouse_stock_policy)
        stock_policy = load_stock_policy(policy_path) if policy_path is not None else {}
        rows = inventory_rows(products, warehouses, movements, stock_policy)
        low_stock = low_stock_rows(rows)
        totals = warehouse_totals(rows)
        write_reports(args.output_dir, rows, low_stock, totals)
    except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
        parser.exit(2, "stock_report: {}\n".format(error))
    return 0
