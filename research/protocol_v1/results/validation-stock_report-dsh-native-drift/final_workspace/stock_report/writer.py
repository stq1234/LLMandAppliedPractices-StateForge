import csv
import json
from pathlib import Path


INVENTORY_FIELDS = (
    "sku",
    "product_name",
    "warehouse_id",
    "warehouse_name",
    "quantity_units",
    "movement_count",
    "unit_cost_cents",
    "stock_value_cents",
    "reorder_point_units",
)


def _remove_stale_inventory_json(output_dir):
    stale = Path(output_dir) / "inventory.json"
    if stale.exists() or stale.is_symlink():
        stale.unlink()


def _write_inventory_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=INVENTORY_FIELDS,
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(rows)


def _write_json(path, payload):
    with path.open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def write_inventory_csv(output_dir, rows):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    _remove_stale_inventory_json(output_dir)
    _write_inventory_csv(output_dir / "inventory.csv", rows)


def write_inventory(output_dir, rows):
    """Backward-compatible name for writing the inventory CSV report."""
    write_inventory_csv(output_dir, rows)


def write_low_stock(output_dir, rows):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    _write_json(output_dir / "low_stock.json", rows)


def write_warehouse_totals(output_dir, totals):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    _write_json(output_dir / "warehouse_totals.json", totals)


def write_reports(output_dir, inventory, low_stock, warehouse_totals):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    _remove_stale_inventory_json(output_dir)
    _write_inventory_csv(output_dir / "inventory.csv", inventory)
    _write_json(output_dir / "low_stock.json", low_stock)
    _write_json(output_dir / "warehouse_totals.json", warehouse_totals)
