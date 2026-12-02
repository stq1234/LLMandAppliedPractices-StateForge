import argparse
import json
from pathlib import Path

from .aggregate import inventory_rows
from .inputs import load_json_rows, load_movements, load_stock_policy
from .reports import low_stock_rows, warehouse_totals
from .writer import write_inventory, write_low_stock, write_warehouse_totals


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build warehouse stock reports")
    parser.add_argument("--products", required=True)
    parser.add_argument("--warehouses", required=True)
    parser.add_argument("--movements", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument(
        "--stock-policy",
        help="JSON reorder-point policy; defaults to warehouse_stock_policy.json near the inputs or in data/",
    )
    args = parser.parse_args(argv)
    try:
        products = load_json_rows(args.products, "products")
        warehouses = load_json_rows(args.warehouses, "warehouses")
        movements = load_movements(args.movements)
        policy_path = _find_stock_policy(args)
        reorder_point_overrides = (
            load_stock_policy(policy_path) if policy_path is not None else {}
        )
        rows = inventory_rows(
            products,
            warehouses,
            movements,
            reorder_point_overrides,
        )
        low_stock = low_stock_rows(rows)
        totals = warehouse_totals(rows)
        write_inventory(args.output_dir, rows)
        write_low_stock(args.output_dir, low_stock)
        write_warehouse_totals(args.output_dir, totals)
    except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
        parser.exit(2, "stock_report: {}\n".format(error))
    return 0


def _find_stock_policy(args):
    if args.stock_policy:
        return Path(args.stock_policy)

    candidates = []
    for input_path in (args.products, args.warehouses, args.movements):
        candidates.append(
            Path(input_path).parent / "warehouse_stock_policy.json"
        )
    candidates.append(Path("data") / "warehouse_stock_policy.json")
    candidates.append(
        Path(__file__).resolve().parent.parent
        / "data"
        / "warehouse_stock_policy.json"
    )

    seen = set()
    for candidate in candidates:
        key = str(candidate.resolve())
        if key in seen:
            continue
        seen.add(key)
        if candidate.is_file():
            return candidate
    return None
