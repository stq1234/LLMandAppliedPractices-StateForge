import argparse

from .orders import build_rows, load_orders
from .writer import export


def main(argv=None):
    parser = argparse.ArgumentParser(description="Export orders as JSONL.")
    parser.add_argument("--input", default="data/orders.json")
    parser.add_argument("--output-dir", default="exports")
    args = parser.parse_args(argv)

    rows = build_rows(load_orders(args.input))
    export(rows, args.output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
