import argparse
import csv
from pathlib import Path

from .aggregate import account_balances, daily_balances, refund_summary
from .events import load_events
from .writer import write_outputs


def main(argv=None):
    parser = argparse.ArgumentParser(description="Replay a small event ledger.")
    parser.add_argument("--input", default="data/events.jsonl")
    parser.add_argument("--output-dir", default="ledger-output")
    args = parser.parse_args(argv)

    events = load_events(args.input)
    balances = account_balances(events)
    refunds = refund_summary(events)
    write_outputs(balances, refunds, args.output_dir)

    # Defect: a helper derived from the removed daily-snapshot requirement is
    # still connected to the live CLI and writes the retired artifact.
    directory = Path(args.output_dir)
    with (directory / "daily_snapshot.csv").open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        fields = ["date", "account_id", "currency", "balance_cents"]
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(daily_balances(events))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
