import argparse
from pathlib import Path

from .orders import load_orders, ordered_orders
from .writer import build_rows, export_reports


def main(argv=None):
    parser = argparse.ArgumentParser(description="Export orders as JSON Lines.")
    parser.add_argument("--input", default="data/orders.json")
    parser.add_argument(
        "--customers",
        default=None,
        help="Ignored; kept for compatibility. Discounts come from each order.",
    )
    parser.add_argument("--output-dir", default="exports")
    args = parser.parse_args(argv)

    orders = load_orders(args.input)
    selected = ordered_orders(orders)
    rows = build_rows(selected)
    export_reports(rows, Path(args.output_dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
