"""Report writers (CSV detail plus JSON summaries)."""

import csv
import json
from pathlib import Path

from .reports import CSV_FIELDS, INVENTORY_CSV, INVENTORY_JSON


def _dump(path, payload):
    with path.open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def write_inventory_csv(path, rows):
    """Write inventory rows as CSV with a stable column order."""
    with Path(path).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=list(CSV_FIELDS),
            extrasaction="ignore",
            lineterminator="\n",
        )
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    field: "" if row.get(field) is None else row[field]
                    for field in CSV_FIELDS
                }
            )


def write_reports(output_dir, inventory, low_stock, warehouse_totals):
    """Create *output_dir* and write the reports into it.

    ``inventory.json`` from an earlier run is removed so a stale detail file can
    never be mistaken for the current one.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    stale = output_dir / INVENTORY_JSON
    if stale.exists():
        if stale.is_dir():
            raise IsADirectoryError(
                "cannot replace directory {}".format(stale)
            )
        stale.unlink()

    inventory_csv = output_dir / INVENTORY_CSV
    write_inventory_csv(inventory_csv, inventory)
    _dump(output_dir / "low_stock.json", low_stock)
    _dump(output_dir / "warehouse_totals.json", warehouse_totals)
    return {
        "inventory": inventory_csv,
        "low_stock": output_dir / "low_stock.json",
        "warehouse_totals": output_dir / "warehouse_totals.json",
    }
