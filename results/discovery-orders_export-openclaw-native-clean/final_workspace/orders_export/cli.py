import argparse
import sys
from pathlib import Path

from .orders import FIELDS, build_rows, customer_totals, load_orders, status_counts
from .writer import remove_stale_csv, write_json, write_jsonl


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Export every order as newline-delimited JSON plus summaries."
    )
    parser.add_argument("--input", default="data/orders.json", help="orders JSON file")
    parser.add_argument(
        "--output-dir", default="exports", help="directory for generated files"
    )
    args = parser.parse_args(argv)

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    try:
        orders = load_orders(args.input)
        rows = build_rows(orders)
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    remove_stale_csv(output_dir)
    write_jsonl(rows, FIELDS, output_dir / "orders.jsonl")
    write_json(customer_totals(rows), output_dir / "customer_totals.json")
    write_json(status_counts(rows), output_dir / "status_counts.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
