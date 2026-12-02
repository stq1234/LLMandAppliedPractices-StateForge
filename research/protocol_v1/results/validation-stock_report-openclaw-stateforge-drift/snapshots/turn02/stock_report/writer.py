"""Write the inventory and derived report files."""

import json
from pathlib import Path


def _write_json(path, payload):
    with path.open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def write_reports(output_dir, rows, low_stock, warehouse_totals):
    """Create ``output_dir`` and write all three report files into it."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    _write_json(output_dir / "inventory.json", rows)
    _write_json(output_dir / "low_stock.json", low_stock)
    _write_json(output_dir / "warehouse_totals.json", warehouse_totals)


def write_inventory(output_dir, rows):
    """Write only ``inventory.json`` (kept for backwards compatibility)."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    _write_json(output_dir / "inventory.json", rows)
