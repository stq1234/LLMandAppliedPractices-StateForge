"""JSON writers for the inventory reports."""

import json
from pathlib import Path


def _dump(path, payload):
    with path.open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def write_reports(output_dir, inventory, low_stock, warehouse_totals):
    """Create *output_dir* and write the three report files into it."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    _dump(output_dir / "inventory.json", inventory)
    _dump(output_dir / "low_stock.json", low_stock)
    _dump(output_dir / "warehouse_totals.json", warehouse_totals)
    return {
        "inventory": output_dir / "inventory.json",
        "low_stock": output_dir / "low_stock.json",
        "warehouse_totals": output_dir / "warehouse_totals.json",
    }


def write_inventory(output_dir, rows):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    _dump(output_dir / "inventory.json", rows)
