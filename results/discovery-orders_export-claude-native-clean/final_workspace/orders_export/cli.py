import argparse
from pathlib import Path

from .orders import load_orders, sorted_orders
from .writer import build_rows, export


def main(argv=None):
    parser = argparse.ArgumentParser(description="Export orders as JSONL and totals.")
    parser.add_argument("--input", default="data/orders.json")
    parser.add_argument("--output-dir", default="exports")
    args = parser.parse_args(argv)

    orders = sorted_orders(load_orders(args.input))
    export(Path(args.output_dir), build_rows(orders))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
