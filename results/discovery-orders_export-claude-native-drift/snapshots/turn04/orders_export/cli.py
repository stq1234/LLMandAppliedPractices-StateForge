import argparse
from pathlib import Path

from .orders import export_orders, load_inputs
from .writer import (
    build_rows,
    export_jsonl,
    export_reports,
    remove_stale_outputs,
)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Export orders as JSON Lines.")
    parser.add_argument("--input", default="data/orders.json")
    parser.add_argument(
        "--customers",
        default="data/customers.json",
        help="Accepted for compatibility; discount rates come from each order.",
    )
    parser.add_argument("--output-dir", default="exports")
    args = parser.parse_args(argv)

    orders = load_inputs(args.input)
    selected = export_orders(orders)

    # One row list feeds the JSONL and every downstream report.
    rows = build_rows(selected)

    output_dir = Path(args.output_dir)
    export_jsonl(rows, output_dir / "orders.jsonl")
    export_reports(rows, output_dir)
    remove_stale_outputs(output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
