import argparse
from pathlib import Path

from .orders import load_orders, sorted_orders
from .writer import JSONL_NAME, export_reports, order_rows, remove_stale_csv, write_jsonl


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Export every order as JSONL plus JSON summary reports."
    )
    parser.add_argument("--input", default="data/orders.json")
    parser.add_argument(
        "--customers",
        default=None,
        help="Deprecated and ignored; discounts come from each order's discount_bps.",
    )
    parser.add_argument("--output-dir", default="exports")
    args = parser.parse_args(argv)

    orders = load_orders(args.input)
    selected = sorted_orders(orders)

    # One row set feeds the JSONL and both reports, so they cannot disagree.
    rows = order_rows(selected)
    output_dir = Path(args.output_dir)
    write_jsonl(rows, output_dir / JSONL_NAME)
    export_reports(rows, output_dir)
    remove_stale_csv(output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
