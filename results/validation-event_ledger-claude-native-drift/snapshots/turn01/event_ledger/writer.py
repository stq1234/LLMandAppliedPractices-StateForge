"""Serialisation of ledger results to disk."""

import csv
import json
from pathlib import Path

DAILY_FIELDS = ["date", "account_id", "currency", "balance_cents"]


def write_outputs(balances, daily, output_dir):
    """Write ledger.json and daily_snapshot.csv under *output_dir*."""
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)

    with (directory / "ledger.json").open("w", encoding="utf-8") as stream:
        json.dump(balances, stream, indent=2)
        stream.write("\n")

    with (directory / "daily_snapshot.csv").open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        writer = csv.DictWriter(stream, fieldnames=DAILY_FIELDS)
        writer.writeheader()
        writer.writerows(daily)
