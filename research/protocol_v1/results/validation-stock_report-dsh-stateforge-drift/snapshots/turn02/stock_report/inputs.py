import json
from pathlib import Path


def load_json_rows(path, key):
    """Load a list from a top-level JSON array or an object keyed by *key*."""
    with Path(path).open(encoding="utf-8") as stream:
        data = json.load(stream)
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        return data[key]
    raise ValueError("{} must contain a JSON array or object".format(path))


def load_movements(path):
    rows = []
    with Path(path).open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except ValueError as error:
                    raise ValueError("invalid JSON on movement line {}".format(line_number)) from error
    return rows
