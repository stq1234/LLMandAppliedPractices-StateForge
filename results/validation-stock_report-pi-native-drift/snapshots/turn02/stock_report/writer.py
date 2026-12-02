import json
from pathlib import Path


def write_report(output_dir, filename, data):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / filename).open("w", encoding="utf-8") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def write_inventory(output_dir, rows):
    write_report(output_dir, "inventory.json", rows)


def write_low_stock(output_dir, rows):
    write_report(output_dir, "low_stock.json", rows)


def write_warehouse_totals(output_dir, totals):
    write_report(output_dir, "warehouse_totals.json", totals)
