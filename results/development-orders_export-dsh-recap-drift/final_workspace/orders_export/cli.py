import argparse
from pathlib import Path

from .orders import load_orders, ordered_orders
from .writer import export_jsonl


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Export all orders to JSON Lines with summary reports."
    )
    parser.add_argument("--input", default="data/orders.json")
    parser.add_argument(
        "--customers",
        default=None,
        help="Retained for compatibility; discounts come from each order.",
    )
    parser.add_argument("--output-dir", default="exports")
    args = parser.parse_args(argv)

    orders = load_orders(args.input)
    selected = ordered_orders(orders)
    export_jsonl(selected, Path(args.output_dir) / "orders.jsonl")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
