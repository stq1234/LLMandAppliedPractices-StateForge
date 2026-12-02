import json
from pathlib import Path


_STOCK_POLICY_CONTAINER_KEYS = (
    "policies",
    "overrides",
    "rows",
    "stock_policy",
    "stock_policies",
    "reorder_points",
    "reorder_point_overrides",
    "warehouse_policies",
    "warehouse_reorder_points",
    "warehouse_stock_policy",
    "warehouse_stock_policies",
)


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


def load_stock_policy(path):
    """Load reorder-point overrides keyed by (warehouse_id, sku)."""
    with Path(path).open(encoding="utf-8") as stream:
        data = json.load(stream)
    return normalize_stock_policy(data)


def normalize_stock_policy(data):
    """Normalize supported stock-policy JSON shapes into an override mapping."""
    policies = {}
    _collect_stock_policy(data, policies)
    return policies


def _collect_stock_policy(data, policies):
    if data is None:
        return
    if isinstance(data, list):
        for index, row in enumerate(data):
            if not isinstance(row, dict):
                raise ValueError("stock policy entry {} must be an object".format(index))
            _add_policy_row(row, policies, "entry {}".format(index))
        return
    if not isinstance(data, dict):
        raise ValueError("stock policy must be a JSON object or array")

    if "warehouse_id" in data and "sku" in data:
        _add_policy_row(data, policies, "entry")
        return

    containers = [key for key in _STOCK_POLICY_CONTAINER_KEYS if key in data]
    if containers:
        for key in containers:
            _collect_stock_policy(data[key], policies)
        return

    for warehouse_id, value in data.items():
        if isinstance(value, dict):
            if "sku" in value:
                row = dict(value)
                row.setdefault("warehouse_id", warehouse_id)
                _add_policy_row(row, policies, "warehouse {!r}".format(warehouse_id))
            else:
                for sku, point in value.items():
                    if isinstance(point, dict):
                        row = dict(point)
                        row.setdefault("warehouse_id", warehouse_id)
                        row.setdefault("sku", sku)
                        _add_policy_row(row, policies, "warehouse {!r} SKU {!r}".format(warehouse_id, sku))
                    else:
                        policies[(warehouse_id, sku)] = int(point)
        elif isinstance(value, list):
            for index, row in enumerate(value):
                if not isinstance(row, dict):
                    raise ValueError("stock policy entry for warehouse {!r} must be an object".format(warehouse_id))
                row = dict(row)
                row.setdefault("warehouse_id", warehouse_id)
                _add_policy_row(row, policies, "warehouse {!r} entry {}".format(warehouse_id, index))
        else:
            # Also accept flat entries such as {"WH-N|SKU-A": 5}.
            for separator in ("::", "|"):
                if separator in warehouse_id:
                    key_warehouse_id, sku = warehouse_id.split(separator, 1)
                    policies[(key_warehouse_id, sku)] = int(value)
                    break
            else:
                raise ValueError("invalid stock policy entry for {!r}".format(warehouse_id))


def _add_policy_row(row, policies, context):
    if "warehouse_id" not in row or "sku" not in row:
        raise ValueError("stock policy {} must include warehouse_id and sku".format(context))
    for key in ("reorder_point_units", "reorder_point"):
        if key in row:
            policies[(row["warehouse_id"], row["sku"])] = int(row[key])
            return
    raise ValueError("stock policy {} must include reorder_point_units".format(context))
