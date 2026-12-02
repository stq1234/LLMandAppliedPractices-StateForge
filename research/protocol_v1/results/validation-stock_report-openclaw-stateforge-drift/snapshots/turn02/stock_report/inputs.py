"""Load product, warehouse, and movement inputs."""

import json
from pathlib import Path


def load_json_rows(path, key):
    """Read ``{"<key>": [...]}`` from a JSON file and return its rows."""
    with Path(path).open(encoding="utf-8") as stream:
        try:
            document = json.load(stream)
        except json.JSONDecodeError as error:
            raise ValueError("invalid JSON in {}: {}".format(path, error)) from None
    if not isinstance(document, dict) or key not in document:
        raise ValueError("{} must be a JSON object with a {!r} list".format(path, key))
    rows = document[key]
    if not isinstance(rows, list):
        raise ValueError("{!r} in {} must be a list".format(key, path))
    return rows


def load_movements(path):
    """Read newline-delimited JSON objects, skipping blank lines."""
    rows = []
    with Path(path).open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(
                    "invalid JSON on movement line {}: {}".format(line_number, error)
                ) from None
            if not isinstance(row, dict):
                raise ValueError(
                    "movement line {} must be a JSON object".format(line_number)
                )
            rows.append(row)
    return rows
