"""Serialisation of ledger results to disk."""

import csv
import json
from pathlib import Path

BALANCE_FIELDS = ["account_id", "currency", "balance_cents", "event_count"]
RETIRED_OUTPUTS = ("ledger.json", "daily_snapshot.csv")


def write_outputs(balances, refunds, output_dir):
    """Write balances.csv and refunds_by_account.json under *output_dir*."""
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    _remove_retired_outputs(directory)

    with (directory / "balances.csv").open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        writer = csv.DictWriter(stream, fieldnames=BALANCE_FIELDS)
        writer.writeheader()
        writer.writerows(balances)

    with (directory / "refunds_by_account.json").open(
        "w", encoding="utf-8"
    ) as stream:
        json.dump(refunds, stream, indent=2)
        stream.write("\n")


def _remove_retired_outputs(directory):
    """Delete outputs from earlier versions that this command no longer writes."""
    for name in RETIRED_OUTPUTS:
        path = directory / name
        # Only unlink regular files; never remove directories that happen to
        # share a retired output name.
        if path.is_file():
            path.unlink()
