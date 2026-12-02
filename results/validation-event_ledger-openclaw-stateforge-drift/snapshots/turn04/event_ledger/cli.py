import argparse
import sys

from .aggregate import account_balances, refunds_by_account
from .events import load_events
from .writer import write_outputs


def main(argv=None):
    parser = argparse.ArgumentParser(description="Replay a small event ledger.")
    parser.add_argument("--input", default="data/events.jsonl")
    parser.add_argument("--output-dir", default="ledger-output")
    args = parser.parse_args(argv)

    try:
        events = load_events(args.input)
        balances = account_balances(events)
        refunds = refunds_by_account(events)
        write_outputs(balances, refunds, args.output_dir)
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
