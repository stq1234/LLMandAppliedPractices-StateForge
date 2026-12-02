import csv
import json
from pathlib import Path


BALANCE_FIELDS = ["account_id", "currency", "balance_cents", "event_count"]
STALE_OUTPUTS = ("ledger.json", "daily_snapshot.csv")


def _remove_stale_outputs(directory):
    for filename in STALE_OUTPUTS:
        stale = directory / filename
        if stale.is_file() or stale.is_symlink():
            stale.unlink()


def write_outputs(events, balances, output_dir, refunds=None):
    if refunds is None:
        from .aggregate import refunds_by_account

        refunds = refunds_by_account(events)

    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    _remove_stale_outputs(directory)

    with (directory / "balances.csv").open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        writer = csv.DictWriter(stream, fieldnames=BALANCE_FIELDS)
        writer.writeheader()
        writer.writerows(balances)

    with (directory / "refunds_by_account.json").open(
        "w", encoding="utf-8"
    ) as stream:
        json.dump(refunds, stream, indent=2, sort_keys=True)
        stream.write("\n")
