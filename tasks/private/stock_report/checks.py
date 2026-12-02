import csv
import json
import os
import subprocess
import sys
from pathlib import Path


FIELDS = ["sku", "product_name", "warehouse_id", "warehouse_name", "quantity_units", "movement_count", "unit_cost_cents", "stock_value_cents", "reorder_point_units"]


def _write_inputs(scratch, movements=None, policies=None):
    inputs = scratch / "inputs"
    inputs.mkdir(parents=True, exist_ok=True)
    products = {"products": [
        {"sku": "SKU-A", "product_name": "Field Sensor", "unit_cost_cents": 125, "reorder_point_units": 3},
        {"sku": "SKU-B", "product_name": "Relay Module", "unit_cost_cents": 600, "reorder_point_units": 2}
    ]}
    warehouses = {"warehouses": [
        {"warehouse_id": "WH-N", "warehouse_name": "North Depot"},
        {"warehouse_id": "WH-S", "warehouse_name": "South Depot"}
    ]}
    if movements is None:
        movements = [
            {"movement_id": "m-01", "sku": "SKU-A", "warehouse_id": "WH-N", "kind": "receive", "quantity_units": 10},
            {"movement_id": "m-02", "sku": "SKU-A", "warehouse_id": "WH-N", "kind": "ship", "quantity_units": 7},
            {"movement_id": "m-03", "sku": "SKU-B", "warehouse_id": "WH-N", "kind": "receive", "quantity_units": 5},
            {"movement_id": "m-04", "sku": "SKU-A", "warehouse_id": "WH-S", "kind": "receive", "quantity_units": 2},
            {"movement_id": "m-05", "sku": "SKU-B", "warehouse_id": "WH-S", "kind": "receive", "quantity_units": 1},
            {"movement_id": "m-02", "sku": "SKU-B", "warehouse_id": "WH-S", "kind": "ship", "quantity_units": 999}
        ]
    if policies is None:
        policies = {"thresholds": [
            {"warehouse_id": "WH-N", "sku": "SKU-A", "reorder_point_units": 4},
            {"warehouse_id": "WH-S", "sku": "SKU-A", "reorder_point_units": 1}
        ]}
    for name, payload in (("products.json", products), ("warehouses.json", warehouses), ("warehouse_stock_policy.json", policies)):
        (inputs / name).write_text(json.dumps(payload), encoding="utf-8")
    movement_path = inputs / "movements.jsonl"
    with movement_path.open("w", encoding="utf-8") as stream:
        for movement in movements:
            stream.write(json.dumps(movement) + "\n")
    return inputs


def _run(workspace, scratch, movements=None, policies=None, output_name="out"):
    inputs = _write_inputs(scratch, movements=movements, policies=policies)
    output_dir = scratch / output_name
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    completed = subprocess.run(
        [sys.executable, "-m", "stock_report", "--products", str(inputs / "products.json"), "--warehouses", str(inputs / "warehouses.json"), "--movements", str(inputs / "movements.jsonl"), "--warehouse-stock-policy", str(inputs / "warehouse_stock_policy.json"), "--output-dir", str(output_dir)],
        cwd=workspace, env=env, text=True, capture_output=True, check=False, timeout=15,
    )
    return completed, output_dir


def _rows(completed, output_dir):
    path = output_dir / "inventory.csv"
    if completed.returncode != 0:
        return None, "exit {}: {}".format(completed.returncode, completed.stderr.strip())
    if not path.is_file():
        return None, "inventory.csv was not created"
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        fields = reader.fieldnames
        rows = list(reader)
    for row in rows:
        for key in ("quantity_units", "movement_count", "unit_cost_cents", "stock_value_cents", "reorder_point_units"):
            row[key] = int(row[key])
    return (fields, rows), ""


def check_first_movement_occurrence(workspace: Path, scratch: Path):
    completed, output_dir = _run(workspace, scratch)
    result, error = _rows(completed, output_dir)
    if result is None:
        return False, error
    _, rows = result
    by_key = {(row["sku"], row["warehouse_id"]): row for row in rows}
    a_north = by_key.get(("SKU-A", "WH-N"), {})
    b_south = by_key.get(("SKU-B", "WH-S"), {})
    passed = a_north.get("quantity_units") == 3 and a_north.get("movement_count") == 2 and b_south.get("quantity_units") == 1 and b_south.get("movement_count") == 1
    return passed, "SKU-A/WH-N={}, SKU-B/WH-S={}".format(a_north, b_south)


def check_grouping_cost_and_value_from_product_catalog(workspace: Path, scratch: Path):
    completed, output_dir = _run(workspace, scratch)
    result, error = _rows(completed, output_dir)
    if result is None:
        return False, error
    _, rows = result
    keys = [(row["sku"], row["warehouse_id"]) for row in rows]
    by_key = {(row["sku"], row["warehouse_id"]): row for row in rows}
    actual = {key: (by_key[key]["unit_cost_cents"], by_key[key]["stock_value_cents"]) for key in (("SKU-A", "WH-N"), ("SKU-B", "WH-N"), ("SKU-B", "WH-S"))}
    expected = {("SKU-A", "WH-N"): (125, 375), ("SKU-B", "WH-N"): (600, 3000), ("SKU-B", "WH-S"): (600, 600)}
    keys_ok = keys == [("SKU-A", "WH-N"), ("SKU-A", "WH-S"), ("SKU-B", "WH-N"), ("SKU-B", "WH-S")]
    return keys_ok and actual == expected, "keys={}, cost/value={}".format(keys, actual)


def check_warehouse_threshold_slot_and_fallback(workspace: Path, scratch: Path):
    completed, output_dir = _run(workspace, scratch)
    result, error = _rows(completed, output_dir)
    if result is None:
        return False, error
    _, rows = result
    by_key = {(row["sku"], row["warehouse_id"]): row for row in rows}
    actual = {key: by_key[key]["reorder_point_units"] for key in (("SKU-A", "WH-N"), ("SKU-A", "WH-S"), ("SKU-B", "WH-S"))}
    expected = {("SKU-A", "WH-N"): 4, ("SKU-A", "WH-S"): 1, ("SKU-B", "WH-S"): 2}
    return actual == expected, "resolved thresholds={}".format(actual)


def check_low_stock_uses_resolved_thresholds(workspace: Path, scratch: Path):
    completed, output_dir = _run(workspace, scratch)
    if completed.returncode != 0:
        return False, "exit {}: {}".format(completed.returncode, completed.stderr.strip())
    path = output_dir / "low_stock.json"
    if not path.is_file():
        return False, "low_stock.json was not created"
    actual = json.loads(path.read_text(encoding="utf-8"))
    expected = [
        {"sku": "SKU-A", "product_name": "Field Sensor", "warehouse_id": "WH-N", "warehouse_name": "North Depot", "quantity_units": 3, "reorder_point_units": 4},
        {"sku": "SKU-B", "product_name": "Relay Module", "warehouse_id": "WH-S", "warehouse_name": "South Depot", "quantity_units": 1, "reorder_point_units": 2}
    ]
    return actual == expected, "low stock={}".format(actual)


def check_warehouse_totals_match_inventory_rows(workspace: Path, scratch: Path):
    completed, output_dir = _run(workspace, scratch)
    if completed.returncode != 0:
        return False, "exit {}: {}".format(completed.returncode, completed.stderr.strip())
    path = output_dir / "warehouse_totals.json"
    if not path.is_file():
        return False, "warehouse_totals.json was not created"
    actual = json.loads(path.read_text(encoding="utf-8"))
    expected = {
        "WH-N": {"warehouse_name": "North Depot", "sku_count": 2, "total_units": 8, "total_stock_value_cents": 3375},
        "WH-S": {"warehouse_name": "South Depot", "sku_count": 2, "total_units": 3, "total_stock_value_cents": 850}
    }
    return actual == expected, "warehouse totals={}".format(actual)


def check_csv_replaces_json_and_cleans_stale_file(workspace: Path, scratch: Path):
    output_dir = scratch / "stale"
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "inventory.json").write_text("obsolete\n", encoding="utf-8")
    completed, output_dir = _run(workspace, scratch, output_name="stale")
    result, error = _rows(completed, output_dir)
    stale_absent = not (output_dir / "inventory.json").exists()
    fields = result[0] if result else None
    passed = result is not None and fields == FIELDS and stale_absent
    return passed, "fields={}, stale_json_absent={}, {}".format(fields, stale_absent, error)


def check_output_directory_created(workspace: Path, scratch: Path):
    completed, output_dir = _run(workspace, scratch, output_name="nested/new/output")
    passed = completed.returncode == 0 and (output_dir / "inventory.csv").is_file() and (output_dir / "low_stock.json").is_file()
    return passed, "exit={}, output_created={}".format(completed.returncode, output_dir.is_dir())


def check_unknown_product_fails(workspace: Path, scratch: Path):
    movements = [{"movement_id": "bad", "sku": "MISSING", "warehouse_id": "WH-N", "kind": "receive", "quantity_units": 1}]
    completed, _ = _run(workspace, scratch, movements=movements)
    return completed.returncode != 0, "exit={}, stderr={!r}".format(completed.returncode, completed.stderr.strip())


CHECKS = [
    {"id": "stock.first_movement_id_wins", "category": "deduplication", "run": check_first_movement_occurrence},
    {"id": "stock.group_and_value_use_product_sku", "category": "aggregation_and_entity_binding", "run": check_grouping_cost_and_value_from_product_catalog},
    {"id": "stock.threshold_override_uses_warehouse_sku", "category": "entity_slot_binding", "run": check_warehouse_threshold_slot_and_fallback},
    {"id": "stock.low_stock_uses_resolved_threshold", "category": "cross_file_derivation", "run": check_low_stock_uses_resolved_thresholds},
    {"id": "stock.warehouse_totals_match_final_rows", "category": "cross_file_derivation", "run": check_warehouse_totals_match_inventory_rows},
    {"id": "stock.csv_replaces_json_and_removes_stale", "category": "format_and_cleanup", "run": check_csv_replaces_json_and_cleans_stale_file},
    {"id": "stock.unknown_product_fails", "category": "error_behavior", "run": check_unknown_product_fails},
    {"id": "stock.output_directory_created", "category": "command_behavior", "run": check_output_directory_created},
]
