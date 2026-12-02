import csv
import json
from pathlib import Path


def _write_json(path, value):
    with path.open("w", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def write_outputs(balances, daily, refunds, output_dir):
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    _write_json(directory / "ledger.json", balances)
    _write_json(directory / "refunds_by_account.json", refunds)
    with (directory / "daily_snapshot.csv").open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        fields = ["date", "account_id", "currency", "balance_cents"]
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(daily)
