import csv
import json
from pathlib import Path

BALANCE_FIELDS = ["account_id", "currency", "balance_cents", "event_count"]
STALE_OUTPUTS = ("ledger.json", "daily_snapshot.csv")


def _write_json(path, value):
    with path.open("w", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def write_outputs(balances, refunds, output_dir):
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)

    for name in STALE_OUTPUTS:
        (directory / name).unlink(missing_ok=True)

    with (directory / "balances.csv").open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        writer = csv.DictWriter(stream, fieldnames=BALANCE_FIELDS)
        writer.writeheader()
        writer.writerows(balances)

    _write_json(directory / "refunds_by_account.json", refunds)
