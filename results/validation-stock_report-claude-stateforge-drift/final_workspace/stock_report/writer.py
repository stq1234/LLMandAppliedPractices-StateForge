import csv
import json
from pathlib import Path

from .reports import INVENTORY_FIELDS


def write_json(output_dir, name, payload):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / name).open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def write_inventory(output_dir, rows):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / "inventory.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=INVENTORY_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    stale = output_dir / "inventory.json"
    if stale.exists():
        stale.unlink()


def write_low_stock(output_dir, rows):
    write_json(output_dir, "low_stock.json", rows)


def write_warehouse_totals(output_dir, totals):
    write_json(output_dir, "warehouse_totals.json", totals)
