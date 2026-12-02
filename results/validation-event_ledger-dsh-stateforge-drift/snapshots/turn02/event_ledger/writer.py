import csv
import json
from pathlib import Path


def write_outputs(events, balances, daily, output_dir, refunds=None):
    if refunds is None:
        from .aggregate import refunds_by_account

        refunds = refunds_by_account(events)

    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / "ledger.json").open("w", encoding="utf-8") as stream:
        json.dump(balances, stream, indent=2, sort_keys=True)
        stream.write("\n")
    with (directory / "refunds_by_account.json").open(
        "w", encoding="utf-8"
    ) as stream:
        json.dump(refunds, stream, indent=2, sort_keys=True)
        stream.write("\n")
    with (directory / "daily_snapshot.csv").open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        fields = ["date", "account_id", "currency", "balance_cents"]
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(daily)
