"""Load product, warehouse, movement, and stock-policy inputs."""

import json
from pathlib import Path

POLICY_KEYS = ("stock_policy", "overrides", "policy")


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


def load_stock_policy(path, required=True):
    """Read per-(warehouse_id, sku) reorder-point overrides.

    Returns ``{(warehouse_id, sku): reorder_point_units}``. An empty mapping is
    returned when ``path`` is absent and ``required`` is false, so callers can
    default to product-level reorder points without a policy file.
    """
    path = Path(path)
    if not path.exists():
        if not required:
            return {}
        raise ValueError("stock policy file not found: {}".format(path))

    with path.open(encoding="utf-8") as stream:
        try:
            document = json.load(stream)
        except json.JSONDecodeError as error:
            raise ValueError("invalid JSON in {}: {}".format(path, error)) from None

    if isinstance(document, list):
        overrides = document
    elif isinstance(document, dict):
        overrides = None
        for key in POLICY_KEYS:
            if key in document:
                overrides = document[key]
                break
        if overrides is None:
            raise ValueError(
                "{} must contain one of the keys: {}".format(
                    path, ", ".join(POLICY_KEYS)
                )
            )
    else:
        raise ValueError("{} must be a JSON object or list".format(path))

    if not isinstance(overrides, list):
        raise ValueError("reorder-point overrides in {} must be a list".format(path))

    policy = {}
    for index, override in enumerate(overrides, 1):
        if not isinstance(override, dict):
            raise ValueError(
                "policy entry {} in {} must be an object".format(index, path)
            )
        try:
            warehouse_id = override["warehouse_id"]
            sku = override["sku"]
            reorder_point = override["reorder_point_units"]
        except KeyError as error:
            raise ValueError(
                "policy entry {} in {} is missing {}".format(index, path, error)
            ) from None
        policy[(warehouse_id, sku)] = reorder_point
    return policy
