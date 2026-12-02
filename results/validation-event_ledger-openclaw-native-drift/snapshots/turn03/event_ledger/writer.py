import csv
import json
from pathlib import Path


STALE_OUTPUTS = ("ledger.json", "daily_snapshot.csv")


def write_outputs(events, balances, output_dir, refunds=None):
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / "balances.csv").open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        fields = ["account_id", "currency", "balance_cents", "event_count"]
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(balances)
    with (directory / "refunds_by_account.json").open(
        "w", encoding="utf-8"
    ) as stream:
        json.dump(refunds or [], stream, indent=2, sort_keys=True)
        stream.write("\n")
    for name in STALE_OUTPUTS:
        stale = directory / name
        if stale.is_file():
            stale.unlink()
