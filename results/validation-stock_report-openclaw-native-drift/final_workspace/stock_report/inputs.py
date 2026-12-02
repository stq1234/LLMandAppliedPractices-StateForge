import json
from pathlib import Path


def load_json_rows(path, key):
    with Path(path).open(encoding="utf-8") as stream:
        payload = json.load(stream)
    if not isinstance(payload, dict) or key not in payload:
        raise ValueError("{} must be a JSON object with a {!r} array".format(path, key))
    rows = payload[key]
    if not isinstance(rows, list):
        raise ValueError("{!r} in {} must be an array".format(key, path))
    return rows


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


def load_policy(path):
    """Load the warehouse stock policy and return its thresholds array."""
    with Path(path).open(encoding="utf-8") as stream:
        payload = json.load(stream)
    if not isinstance(payload, dict) or "thresholds" not in payload:
        raise ValueError("{} must be a JSON object with a 'thresholds' array".format(path))
    thresholds = payload["thresholds"]
    if not isinstance(thresholds, list):
        raise ValueError("'thresholds' in {} must be an array".format(path))
    for entry in thresholds:
        if not isinstance(entry, dict):
            raise ValueError("each threshold in {} must be an object".format(path))
        for field in ("warehouse_id", "sku", "reorder_point_units"):
            if field not in entry:
                raise ValueError("threshold in {} is missing {!r}".format(path, field))
    return thresholds
