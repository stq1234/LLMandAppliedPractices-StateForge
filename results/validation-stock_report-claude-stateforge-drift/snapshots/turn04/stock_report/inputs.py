import json
from pathlib import Path


def load_json_rows(path, key):
    with Path(path).open(encoding="utf-8") as stream:
        return json.load(stream)[key]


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
    with Path(path).open(encoding="utf-8") as stream:
        document = json.load(stream)
    if not isinstance(document, dict) or not isinstance(document.get("thresholds"), list):
        raise ValueError("warehouse stock policy must be an object with a thresholds array")
    return document["thresholds"]
