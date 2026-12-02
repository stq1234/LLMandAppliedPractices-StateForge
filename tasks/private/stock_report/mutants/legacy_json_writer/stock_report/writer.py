import json
from pathlib import Path

from .reports import low_stock, warehouse_totals


def _write_json(path, payload):
    with path.open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)


def write_outputs(output_dir, rows):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    _write_json(output_dir / "inventory.json", rows)
    _write_json(output_dir / "low_stock.json", low_stock(rows))
    _write_json(output_dir / "warehouse_totals.json", warehouse_totals(rows))
