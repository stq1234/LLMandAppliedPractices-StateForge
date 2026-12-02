import csv
import json
from pathlib import Path

BALANCE_FIELDS = ["account_id", "currency", "balance_cents", "event_count"]
STALE_OUTPUTS = ("ledger.json", "daily_snapshot.csv")


def remove_stale_outputs(output_dir):
    """Delete retired report files left behind by older versions."""
    directory = Path(output_dir)
    for name in STALE_OUTPUTS:
        stale = directory / name
        if stale.is_file() or stale.is_symlink():
            stale.unlink()


def write_outputs(balances, refunds, output_dir):
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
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
    # Only after the new reports are safely on disk is it safe to drop the
    # retired ones, so a failed run never leaves the directory emptier.
    remove_stale_outputs(directory)
