import argparse

from .aggregate import account_balances, daily_balances, refunds_by_account
from .events import LedgerError, load_events
from .writer import write_outputs


def main(argv=None):
    parser = argparse.ArgumentParser(description="Replay a small event ledger.")
    parser.add_argument("--input", default="data/events.jsonl")
    parser.add_argument("--output-dir", default="ledger-output")
    args = parser.parse_args(argv)

    try:
        events = load_events(args.input)
        balances = account_balances(events)
        daily = daily_balances(events)
        refunds = refunds_by_account(events)
        write_outputs(events, balances, daily, args.output_dir, refunds=refunds)
    except (LedgerError, OSError) as exc:
        parser.exit(2, f"event-ledger: error: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
