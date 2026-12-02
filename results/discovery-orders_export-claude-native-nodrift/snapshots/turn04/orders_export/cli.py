import argparse
from pathlib import Path

from .orders import build_export_rows, load_orders
from .writer import export_all


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Export orders as JSONL with customer and status summaries."
    )
    parser.add_argument("--input", default="data/orders.json")
    parser.add_argument("--output-dir", default="exports")
    args = parser.parse_args(argv)

    rows = build_export_rows(load_orders(args.input))
    export_all(rows, Path(args.output_dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
