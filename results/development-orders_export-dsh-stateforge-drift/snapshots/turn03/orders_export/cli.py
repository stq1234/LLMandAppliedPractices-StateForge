import argparse
from pathlib import Path

from .orders import exported_orders, load_inputs
from .writer import export


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Export orders to JSON Lines and JSON reports."
    )
    parser.add_argument("--input", default="data/orders.json")
    parser.add_argument("--customers", default="data/customers.json")
    parser.add_argument("--output-dir", default="exports")
    args = parser.parse_args(argv)

    orders, _customers = load_inputs(args.input, args.customers)
    export(exported_orders(orders), Path(args.output_dir) / "orders.jsonl")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
