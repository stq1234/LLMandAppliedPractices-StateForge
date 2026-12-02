import argparse
from pathlib import Path

from .orders import InputError, load_orders, sort_orders
from .writer import build_rows, write_exports


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Export all orders as JSONL plus customer and status summaries."
    )
    parser.add_argument("--input", default="data/orders.json")
    parser.add_argument("--output-dir", default="exports")
    args = parser.parse_args(argv)

    try:
        rows = build_rows(sort_orders(load_orders(args.input)))
    except (OSError, ValueError) as exc:
        parser.exit(2, f"error: {exc}\n")

    write_exports(rows, Path(args.output_dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
