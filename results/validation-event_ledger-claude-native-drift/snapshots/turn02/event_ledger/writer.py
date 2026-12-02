"""Serialisation of ledger results to disk."""

import csv
import json
from pathlib import Path

DAILY_FIELDS = ["date", "account_id", "currency", "balance_cents"]


def write_outputs(balances, daily, refunds, output_dir):
    """Write ledger.json, daily_snapshot.csv, and refunds_by_account.json."""
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)

    _write_json(directory / "ledger.json", balances)
    _write_json(directory / "refunds_by_account.json", refunds)

    with (directory / "daily_snapshot.csv").open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        writer = csv.DictWriter(stream, fieldnames=DAILY_FIELDS)
        writer.writeheader()
        writer.writerows(daily)


def _write_json(path, payload):
    with path.open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, indent=2)
        stream.write("\n")
