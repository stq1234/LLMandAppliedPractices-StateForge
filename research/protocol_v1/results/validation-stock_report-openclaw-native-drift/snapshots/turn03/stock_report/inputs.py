"""Readers for the JSON and JSON Lines inputs."""

import json
from pathlib import Path


def _fail(path, message):
    raise ValueError("{}: {}".format(path, message))


def load_json_rows(path, key):
    """Load a list of objects from a JSON document.

    The document may be a top-level list or an object that holds the list
    under *key*. As a convenience, an object with exactly one list value is
    also accepted (for example ``{"items": [...]}``).
    """
    with Path(path).open(encoding="utf-8-sig") as stream:
        data = json.load(stream)

    if isinstance(data, list):
        rows = data
    elif isinstance(data, dict):
        if key in data:
            rows = data[key]
        else:
            lists = [value for value in data.values() if isinstance(value, list)]
            if len(lists) != 1:
                _fail(path, "expected a {!r} list".format(key))
            rows = lists[0]
    else:
        _fail(path, "expected a JSON list or object")

    if not isinstance(rows, list):
        _fail(path, "{!r} must be a list".format(key))
    return rows


def load_movements(path):
    """Read JSON Lines movements, skipping blank lines."""
    rows = []
    with Path(path).open(encoding="utf-8-sig") as stream:
        for line_number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except ValueError as error:
                raise ValueError(
                    "{}: invalid JSON on line {}".format(path, line_number)
                ) from error
    return rows
