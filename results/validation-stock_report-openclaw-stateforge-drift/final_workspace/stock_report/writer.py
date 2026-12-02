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


def _output_dir(output_dir):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir


def write_json(output_dir, name, payload):
    with (_output_dir(output_dir) / name).open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def write_inventory_csv(output_dir, rows):
    path = _output_dir(output_dir) / "inventory.csv"
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=INVENTORY_COLUMNS, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({column: row[column] for column in INVENTORY_COLUMNS})


def remove_stale_inventory_json(output_dir):
    path = Path(output_dir) / "inventory.json"
    if path.is_file():
        path.unlink()


def write_low_stock(output_dir, rows):
    write_json(output_dir, "low_stock.json", rows)


def write_warehouse_totals(output_dir, totals):
    write_json(output_dir, "warehouse_totals.json", totals)
