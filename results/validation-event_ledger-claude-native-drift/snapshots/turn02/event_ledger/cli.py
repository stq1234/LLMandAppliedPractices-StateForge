"""Command-line entry point for the event ledger."""

import argparse
import sys

from .aggregate import account_balances, daily_balances, refunds_by_account
from .events import EventError, load_events
from .writer import write_outputs


def main(argv=None):
    parser = argparse.ArgumentParser(description="Replay a small event ledger.")
    parser.add_argument("--input", default="data/events.jsonl")
    parser.add_argument("--output-dir", default="ledger-output")
    args = parser.parse_args(argv)

    try:
        events = load_events(args.input)
    except OSError as exc:
        print(f"error: cannot read {args.input}: {exc}", file=sys.stderr)
        return 2
    except EventError as exc:
        print(f"error: {args.input}: {exc}", file=sys.stderr)
        return 2

    balances = account_balances(events)
    daily = daily_balances(events)
    refunds = refunds_by_account(events)
    write_outputs(balances, daily, refunds, args.output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
