import argparse
from pathlib import Path

from .orders import exportable_orders, load_inputs
from .writer import build_rows, write_customer_totals, write_jsonl, write_status_counts


def remove_stale_csv(output_dir):
    """Delete a leftover orders.csv from a previous CSV-based run."""
    stale = Path(output_dir) / "orders.csv"
    if stale.is_file():
        stale.unlink()
        return True
    return False


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Export orders as JSONL, with customer and status reports."
    )
    parser.add_argument("--input", default="data/orders.json")
    parser.add_argument("--customers", default="data/customers.json")
    parser.add_argument("--output-dir", default="exports")
    args = parser.parse_args(argv)

    orders, customers = load_inputs(args.input, args.customers)
    rows = build_rows(exportable_orders(orders))

    output_dir = Path(args.output_dir)
    write_jsonl(rows, output_dir / "orders.jsonl")
    write_customer_totals(rows, output_dir / "customer_totals.json")
    write_status_counts(rows, output_dir / "status_counts.json")
    remove_stale_csv(output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
