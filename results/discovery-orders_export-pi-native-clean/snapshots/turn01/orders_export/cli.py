import argparse
from pathlib import Path

from .orders import build_rows, load_orders
from .writer import export_rows


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Export orders as JSONL with customer and status summaries."
    )
    parser.add_argument("--input", default="data/orders.json")
    parser.add_argument("--output-dir", default="exports")
    # Accepted for compatibility with the old command; order data now owns rates.
    parser.add_argument("--customers", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    orders = load_orders(args.input)
    rows = build_rows(orders)
    export_rows(rows, Path(args.output_dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
