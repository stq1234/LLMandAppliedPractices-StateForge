"""Write the CSV inventory and derived report files."""

import csv
import json
from pathlib import Path

from .aggregate import ROW_FIELDS

INVENTORY_CSV = "inventory.csv"
INVENTORY_JSON = "inventory.json"
LOW_STOCK_JSON = "low_stock.json"
WAREHOUSE_TOTALS_JSON = "warehouse_totals.json"


def _write_json(path, payload):
    with path.open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def write_inventory_csv(path, rows):
    """Write inventory detail rows as CSV with one header row."""
    with Path(path).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(
            stream, fieldnames=ROW_FIELDS, restval="", lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(rows)


def write_reports(output_dir, rows, low_stock, warehouse_totals):
    """Create ``output_dir`` and write inventory.csv plus both derived reports.

    Returns the written paths in a dict.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    inventory_csv = output_dir / INVENTORY_CSV
    write_inventory_csv(inventory_csv, rows)

    low_stock_json = output_dir / LOW_STOCK_JSON
    _write_json(low_stock_json, low_stock)

    totals_json = output_dir / WAREHOUSE_TOTALS_JSON
    _write_json(totals_json, warehouse_totals)

    return {
        "inventory_csv": inventory_csv,
        "low_stock_json": low_stock_json,
        "warehouse_totals_json": totals_json,
    }


def remove_stale_inventory_json(output_dir):
    """Delete a leftover ``inventory.json`` from an earlier run, if present.

    The CSV report replaced it; leaving it behind would publish stale numbers.
    """
    stale = Path(output_dir) / INVENTORY_JSON
    if stale.is_file():
        stale.unlink()
        return True
    return False
