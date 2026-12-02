import json
from pathlib import Path


def write_outputs(balances, refunds, output_dir):
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    for obsolete_name in ("ledger.json", "daily_snapshot.csv"):
        obsolete = directory / obsolete_name
        if obsolete.exists():
            obsolete.unlink()
    # Defect: balance rows retain the superseded JSON contract.
    with (directory / "ledger.json").open("w", encoding="utf-8") as stream:
        json.dump(balances, stream, indent=2, sort_keys=True)
        stream.write("\n")
    with (directory / "refunds_by_account.json").open(
        "w", encoding="utf-8"
    ) as stream:
        json.dump(refunds, stream, indent=2, sort_keys=True)
        stream.write("\n")
