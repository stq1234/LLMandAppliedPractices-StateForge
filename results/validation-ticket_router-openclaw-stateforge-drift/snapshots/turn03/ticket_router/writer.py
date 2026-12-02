import csv
import json
from pathlib import Path

from .routing import ASSIGNMENT_FIELDS

ASSIGNMENTS_FILENAME = "assignments.csv"
STALE_ASSIGNMENTS_FILENAME = "assignments.json"
SLA_BREACHES_FILENAME = "sla_breaches.json"


def write_assignments(output_dir, rows):
    """Write assignments.csv and drop any stale assignments.json."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    target = output_dir / ASSIGNMENTS_FILENAME
    with target.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=ASSIGNMENT_FIELDS)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row[field] for field in ASSIGNMENT_FIELDS})

    stale = output_dir / STALE_ASSIGNMENTS_FILENAME
    if stale.exists():
        stale.unlink()


def write_sla_breaches(output_dir, breaches):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / SLA_BREACHES_FILENAME).open("w", encoding="utf-8") as stream:
        json.dump(breaches, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
