"""Per-warehouse reorder point overrides."""

import json
from pathlib import Path

from .aggregate import as_int

POLICY_FILENAME = "warehouse_stock_policy.json"


def _entry(warehouse_id, sku, value, source):
    if not isinstance(warehouse_id, str) or not warehouse_id:
        raise ValueError("{}: override needs a warehouse_id".format(source))
    if not isinstance(sku, str) or not sku:
        raise ValueError("{}: override needs a sku".format(source))
    if isinstance(value, dict):
        if "reorder_point_units" not in value:
            raise ValueError(
                "{}: override for {}/{} is missing reorder_point_units".format(
                    source, warehouse_id, sku
                )
            )
        value = value["reorder_point_units"]
    return (warehouse_id, sku), as_int(
        value, "override {}/{} reorder_point_units".format(warehouse_id, sku)
    )


def parse_stock_policy(data, source="stock policy"):
    """Normalise a policy document into {(warehouse_id, sku): reorder_point}."""
    overrides = {}

    if isinstance(data, list):
        entries = data
        for position, row in enumerate(entries, 1):
            if not isinstance(row, dict):
                raise ValueError(
                    "{}: override {} must be an object".format(source, position)
                )
            for field in ("warehouse_id", "sku"):
                if field not in row:
                    raise ValueError(
                        "{}: override {} is missing {!r}".format(
                            source, position, field
                        )
                    )
            key, value = _entry(
                row["warehouse_id"],
                row["sku"],
                {k: v for k, v in row.items() if k not in ("warehouse_id", "sku")},
                source,
            )
            overrides[key] = value
        return overrides

    if not isinstance(data, dict):
        raise ValueError("{}: expected a JSON object or list".format(source))

    entries = None
    for key in ("overrides", "policies", "warehouse_stock_policy"):
        if key in data:
            entries = data[key]
            break

    if entries is not None:
        return parse_stock_policy(entries, source)

    # Mapping form: {"WH-N": {"SKU-A": 5}} or {"WH-N": {"SKU-A": {"reorder_point_units": 5}}}
    for warehouse_id, by_sku in data.items():
        if not isinstance(by_sku, dict):
            raise ValueError(
                "{}: warehouse {!r} must map SKUs to reorder points".format(
                    source, warehouse_id
                )
            )
        for sku, value in by_sku.items():
            key, point = _entry(warehouse_id, sku, value, source)
            overrides[key] = point
    return overrides


def load_stock_policy(path):
    with Path(path).open(encoding="utf-8-sig") as stream:
        return parse_stock_policy(json.load(stream), str(path))


def find_stock_policy(products_path, explicit=None):
    """Return the policy path to use, or None when no policy file exists."""
    if explicit:
        return Path(explicit)
    candidate = Path(products_path).parent / POLICY_FILENAME
    if candidate.is_file():
        return candidate
    return None
