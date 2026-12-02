import csv
import json
from pathlib import Path


INVENTORY_COLUMNS = (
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


def _write_json(output_dir, filename, data):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / filename).open("w", encoding="utf-8") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def write_inventory(output_dir, rows):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    stale_path = output_dir / "inventory.json"
    try:
        stale_path.unlink()
    except FileNotFoundError:
        pass
    with (output_dir / "inventory.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=INVENTORY_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def write_low_stock(output_dir, rows):
    _write_json(output_dir, "low_stock.json", rows)


def write_warehouse_totals(output_dir, totals):
    _write_json(output_dir, "warehouse_totals.json", totals)


def write_reports(output_dir, inventory_rows, low_stock_rows, warehouse_totals):
    write_inventory(output_dir, inventory_rows)
    write_low_stock(output_dir, low_stock_rows)
    write_warehouse_totals(output_dir, warehouse_totals)
