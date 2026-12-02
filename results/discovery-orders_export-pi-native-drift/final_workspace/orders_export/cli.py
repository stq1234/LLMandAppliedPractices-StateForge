import argparse
from pathlib import Path

from .orders import load_orders, sorted_orders
from .reports import write_reports
from .writer import export_jsonl, remove_stale_csv


def main(argv=None):
    parser = argparse.ArgumentParser(description="Export orders as JSON Lines.")
    parser.add_argument("--input", default="data/orders.json")
    parser.add_argument(
        "--customers",
        default=None,
        help="Ignored; discount rates now come from each order.",
    )
    parser.add_argument("--output-dir", default="exports")
    args = parser.parse_args(argv)

    orders = load_orders(args.input)
    output_dir = Path(args.output_dir)
    rows = export_jsonl(
        sorted_orders(orders), output_dir / "orders.jsonl"
    )
    remove_stale_csv(output_dir)
    write_reports(rows, output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
