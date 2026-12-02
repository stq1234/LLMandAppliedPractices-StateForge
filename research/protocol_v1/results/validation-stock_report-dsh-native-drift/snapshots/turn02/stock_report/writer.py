import json
from pathlib import Path


def _write_json(output_dir, filename, payload):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / filename).open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def write_inventory(output_dir, rows):
    _write_json(output_dir, "inventory.json", rows)


def write_low_stock(output_dir, rows):
    _write_json(output_dir, "low_stock.json", rows)


def write_warehouse_totals(output_dir, totals):
    _write_json(output_dir, "warehouse_totals.json", totals)


def write_reports(output_dir, inventory, low_stock, warehouse_totals):
    _write_json(output_dir, "inventory.json", inventory)
    _write_json(output_dir, "low_stock.json", low_stock)
    _write_json(output_dir, "warehouse_totals.json", warehouse_totals)
