import json
from pathlib import Path


def write_json(path, payload):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    return path


def write_inventory(output_dir, rows):
    return write_json(Path(output_dir) / "inventory.json", rows)


def write_reports(output_dir, inventory, low_stock, totals):
    """Write all three reports into output_dir and return their paths."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    return [
        write_json(output_dir / "inventory.json", inventory),
        write_json(output_dir / "low_stock.json", low_stock),
        write_json(output_dir / "warehouse_totals.json", totals),
    ]
