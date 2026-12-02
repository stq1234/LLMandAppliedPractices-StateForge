import json
from pathlib import Path


def load_json_rows(path, key):
    with Path(path).open(encoding="utf-8") as stream:
        data = json.load(stream)
    if isinstance(data, list):
        return data
    return data[key]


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


def load_warehouse_stock_policy(path):
    with Path(path).open(encoding="utf-8") as stream:
        data = json.load(stream)
    entries = data["thresholds"] if isinstance(data, dict) else data
    thresholds = {}
    for entry in entries:
        key = (entry["warehouse_id"], entry["sku"])
        thresholds[key] = int(entry["reorder_point_units"])
    return thresholds
