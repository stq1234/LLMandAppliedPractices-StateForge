import csv
import json
from pathlib import Path


ASSIGNMENT_FIELDS = (
    "ticket_id",
    "customer_id",
    "service_contract_id",
    "category",
    "queue_id",
    "priority",
    "routed_by",
    "opened_at",
    "due_at",
)


def write_assignments(output_dir, rows):
    """Write assignments.csv and drop any leftover assignments.json."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    assignments = output_dir / "assignments.csv"
    with assignments.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=ASSIGNMENT_FIELDS, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: _cell(row.get(field)) for field in ASSIGNMENT_FIELDS})

    stale = output_dir / "assignments.json"
    if stale.exists():
        stale.unlink()
    return assignments


def write_breaches(output_dir, breaches):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / "sla_breaches.json").open("w", encoding="utf-8") as stream:
        json.dump(breaches, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def _cell(value):
    return "" if value is None else value
