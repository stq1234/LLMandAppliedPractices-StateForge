import csv
import json
from pathlib import Path

CSV_FIELDS = (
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

STALE_ARTIFACTS = ("inventory.json",)


def write_json(path, payload):
    path = Path(path)
    with path.open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    return path


def write_inventory_csv(path, rows):
    path = Path(path)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=CSV_FIELDS, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row[field] for field in CSV_FIELDS})
    return path


def write_reports(output_dir, inventory, low_stock, totals):
    """Write inventory.csv plus both JSON reports into output_dir."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    for name in STALE_ARTIFACTS:
        stale = output_dir / name
        if stale.is_file() or stale.is_symlink():
            stale.unlink()
    return [
        write_inventory_csv(output_dir / "inventory.csv", inventory),
        write_json(output_dir / "low_stock.json", low_stock),
        write_json(output_dir / "warehouse_totals.json", totals),
    ]
