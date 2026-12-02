import argparse
from pathlib import Path

from .orders import load_inputs, sorted_orders
from .writer import export_jsonl


def main(argv=None):
    parser = argparse.ArgumentParser(description="Export orders as JSONL.")
    parser.add_argument("--input", default="data/orders.json")
    parser.add_argument(
        "--customers",
        default="data/customers.json",
        help="Ignored; discount rates are read from each order.",
    )
    parser.add_argument("--output-dir", default="exports")
    args = parser.parse_args(argv)

    orders, _customers = load_inputs(args.input)
    selected = sorted_orders(orders)
    export_jsonl(selected, Path(args.output_dir) / "orders.jsonl")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
