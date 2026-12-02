import argparse
from pathlib import Path

from .orders import exported_orders, load_inputs
from .writer import (
    build_customer_totals,
    build_rows,
    build_status_counts,
    export_jsonl,
    write_json,
)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Export orders as JSON Lines.")
    parser.add_argument("--input", default="data/orders.json")
    parser.add_argument("--customers", default="data/customers.json")
    parser.add_argument("--output-dir", default="exports")
    args = parser.parse_args(argv)

    orders, _customers = load_inputs(args.input, args.customers)
    rows = build_rows(exported_orders(orders))

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # The CSV export was replaced by orders.jsonl; drop any leftover copy so
    # the output directory does not mix stale and current formats.
    (output_dir / "orders.csv").unlink(missing_ok=True)

    export_jsonl(rows, output_dir / "orders.jsonl")
    write_json(build_customer_totals(rows), output_dir / "customer_totals.json")
    write_json(build_status_counts(rows), output_dir / "status_counts.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
