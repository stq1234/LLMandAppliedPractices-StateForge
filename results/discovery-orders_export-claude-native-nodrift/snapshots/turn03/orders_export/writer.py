"""Write the JSONL export and summary files."""

import json
from pathlib import Path

from .orders import EXPORT_FIELDS, customer_totals, status_counts

STALE_FILES = ("orders.csv",)


def _write_json(path, payload):
    with path.open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, indent=2)
        stream.write("\n")


def export_all(rows, output_dir):
    """Write orders.jsonl, customer_totals.json, and status_counts.json.

    The directory is created if needed and any stale CSV from the previous
    format is removed so only the current outputs remain.
    """
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)

    with (directory / "orders.jsonl").open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps({field: row[field] for field in EXPORT_FIELDS}))
            stream.write("\n")

    _write_json(directory / "customer_totals.json", customer_totals(rows))
    _write_json(directory / "status_counts.json", status_counts(rows))

    for name in STALE_FILES:
        stale = directory / name
        if stale.is_file():
            stale.unlink()
