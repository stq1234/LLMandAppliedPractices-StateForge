import argparse
from pathlib import Path

from .orders import load_orders, sort_orders
from .writer import write_exports


def main(argv=None):
    parser = argparse.ArgumentParser(description="Export orders as JSONL.")
    parser.add_argument("--input", default="data/orders.json")
    parser.add_argument("--output-dir", default="exports")
    args = parser.parse_args(argv)

    orders = load_orders(args.input)
    write_exports(sort_orders(orders), Path(args.output_dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
