import csv
import json
from pathlib import Path

from .reports import low_stock, warehouse_totals


FIELDS = ["sku", "product_name", "warehouse_id", "warehouse_name", "quantity_units", "movement_count", "unit_cost_cents", "stock_value_cents", "reorder_point_units"]


def _write_json(path, payload):
    with path.open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2, sort_keys=True)
        stream.write("\n")


def write_outputs(output_dir, rows):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "inventory.json").unlink(missing_ok=True)
    with (output_dir / "inventory.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    _write_json(output_dir / "low_stock.json", low_stock(rows))
    _write_json(output_dir / "warehouse_totals.json", warehouse_totals(rows))
