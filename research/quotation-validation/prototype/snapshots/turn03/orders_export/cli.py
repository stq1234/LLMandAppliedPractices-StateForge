import argparse
from pathlib import Path

from .orders import load_inputs, sorted_orders
from .reports import write_reports
from .writer import build_rows, remove_stale_csv, write_jsonl_rows


def main(argv=None):
    parser = argparse.ArgumentParser(description="Export orders as JSONL.")
    parser.add_argument("--input", default="data/orders.json")
    parser.add_argument("--customers", default="data/customers.json")
    parser.add_argument("--output-dir", default="exports")
    args = parser.parse_args(argv)

    orders, _customers = load_inputs(args.input, args.customers)
    selected = sorted_orders(orders)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    remove_stale_csv(output_dir)

    rows = build_rows(selected)
    write_jsonl_rows(rows, output_dir / "orders.jsonl")
    write_reports(rows, output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
