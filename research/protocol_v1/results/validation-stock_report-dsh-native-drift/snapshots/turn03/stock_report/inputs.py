import json
from pathlib import Path


_POLICY_CONTAINERS = (
    "overrides",
    "policies",
    "warehouse_overrides",
    "warehouse_stock_policy",
    "warehouse_stock_policies",
    "stock_policy",
    "policy",
    "items",
    "rows",
    "data",
)

_POLICY_VALUE_KEYS = ("reorder_point_units", "reorder_point")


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


def load_stock_policy(path):
    """Load per-(warehouse, SKU) reorder point overrides from a JSON file."""
    with Path(path).open(encoding="utf-8") as stream:
        return normalize_stock_policy(json.load(stream))


def normalize_stock_policy(payload):
    """Normalize supported policy JSON shapes to {(warehouse_id, sku): value}."""
    overrides = {}
    _collect_stock_policy(payload, overrides)
    return overrides


def _collect_stock_policy(payload, overrides):
    if payload is None:
        return
    if isinstance(payload, dict):
        if payload and all(isinstance(key, tuple) and len(key) == 2 for key in payload):
            for key, value in payload.items():
                overrides[(key[0], key[1])] = _policy_value(value)
            return
        if "warehouse_id" in payload and "sku" in payload:
            _add_policy_entry(payload, overrides)
            return
        for container in _POLICY_CONTAINERS:
            if container in payload:
                _collect_stock_policy(payload[container], overrides)
                return
        for warehouse_id, value in payload.items():
            composite = _split_composite_key(warehouse_id)
            if composite is not None:
                overrides[composite] = _policy_value(value)
            elif isinstance(value, dict):
                if "sku" in value:
                    _add_policy_entry(
                        dict(value, warehouse_id=warehouse_id),
                        overrides,
                    )
                else:
                    for sku, reorder_point in value.items():
                        overrides[(warehouse_id, sku)] = _policy_value(reorder_point)
            elif isinstance(value, list):
                for entry in value:
                    if not isinstance(entry, dict) or "sku" not in entry:
                        raise ValueError("invalid stock policy entry")
                    _add_policy_entry(
                        dict(entry, warehouse_id=warehouse_id),
                        overrides,
                    )
            else:
                raise ValueError("invalid stock policy entry for {!r}".format(warehouse_id))
        return
    if isinstance(payload, list):
        for entry in payload:
            if not isinstance(entry, dict):
                raise ValueError("invalid stock policy entry")
            _add_policy_entry(entry, overrides)
        return
    raise TypeError("stock policy must be a JSON object or array")


def _add_policy_entry(entry, overrides):
    if "warehouse_id" not in entry or "sku" not in entry:
        raise ValueError("stock policy entries require warehouse_id and sku")
    overrides[(entry["warehouse_id"], entry["sku"])] = _policy_value(entry)


def _policy_value(value):
    if isinstance(value, dict):
        for key in _POLICY_VALUE_KEYS:
            if key in value:
                return int(value[key])
        raise ValueError("stock policy override is missing reorder_point_units")
    return int(value)


def _split_composite_key(value):
    if not isinstance(value, str):
        return None
    for separator in ("::", "|", "/", ":"):
        if separator in value:
            warehouse_id, sku = value.split(separator, 1)
            if warehouse_id and sku:
                return warehouse_id, sku
    return None
