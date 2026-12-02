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


def write_report(output_dir, filename, data):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / filename).open("w", encoding="utf-8") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def write_inventory(output_dir, rows):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / "inventory.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=INVENTORY_COLUMNS,
            extrasaction="ignore",
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(rows)
    try:
        (output_dir / "inventory.json").unlink()
    except FileNotFoundError:
        pass


def write_low_stock(output_dir, rows):
    write_report(output_dir, "low_stock.json", rows)


def write_warehouse_totals(output_dir, totals):
    write_report(output_dir, "warehouse_totals.json", totals)
