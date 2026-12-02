import csv
import json
from pathlib import Path


BALANCE_FIELDS = ["account_id", "currency", "balance_cents", "event_count"]


def write_outputs(balances, refunds, output_dir):
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    for obsolete_name in ("ledger.json", "daily_snapshot.csv"):
        obsolete = directory / obsolete_name
        if obsolete.exists():
            obsolete.unlink()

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
