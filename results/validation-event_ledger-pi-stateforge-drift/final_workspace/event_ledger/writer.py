import csv
import json
from pathlib import Path


def write_outputs(events, balances, output_dir, refunds=None):
    if refunds is None:
        from .aggregate import refund_totals

        refunds = refund_totals(events)

    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    for stale_name in ("ledger.json", "daily_snapshot.csv"):
        stale_path = directory / stale_name
        try:
            stale_path.unlink()
        except FileNotFoundError:
            pass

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
        json.dump(refunds, stream, indent=2, sort_keys=True)
        stream.write("\n")
