"""Output writers for the order export.

Everything is written from one in-memory row list so every artifact describes
the same rows.
"""

import json
import os
from pathlib import Path


def write_jsonl(rows, fields, output_path):
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            record = {field: row[field] for field in fields}
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")


def write_json(payload, output_path):
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2, sort_keys=True)
        stream.write("\n")


def remove_stale_csv(output_dir):
    """Drop a leftover orders.csv from the previous CSV format."""
    stale = Path(output_dir) / "orders.csv"
    if stale.exists() or stale.is_symlink():
        try:
            os.remove(stale)
        except FileNotFoundError:
            pass
        return True
    return False
