import json
from pathlib import Path


def load_json_rows(path, key):
    with Path(path).open(encoding="utf-8") as stream:
        data = json.load(stream)
    if isinstance(data, dict):
        rows = data[key]
    elif isinstance(data, list):
        rows = data
    else:
        raise ValueError("{} must contain a JSON object or list".format(path))
    if not isinstance(rows, list):
        raise ValueError("{} must contain a list of rows".format(path))
    return rows


def load_warehouse_stock_policy(path):
    with Path(path).open(encoding="utf-8") as stream:
        data = json.load(stream)
    if not isinstance(data, dict):
        raise ValueError("{} must contain a JSON object".format(path))
    thresholds = data["thresholds"]
    if not isinstance(thresholds, list):
        raise ValueError("{} thresholds must be a list".format(path))
    return thresholds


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
