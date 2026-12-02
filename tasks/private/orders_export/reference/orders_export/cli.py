import argparse
from pathlib import Path

from .orders import load_orders, oldest_first
from .writer import make_rows, write_exports


def main(argv=None):
    parser = argparse.ArgumentParser(description="Export order details and totals.")
    parser.add_argument("--input", default="data/orders.json")
    parser.add_argument("--output-dir", default="exports")
    args = parser.parse_args(argv)

    rows = make_rows(oldest_first(load_orders(args.input)))
    write_exports(rows, Path(args.output_dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
