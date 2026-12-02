import csv
import json
from pathlib import Path


ASSIGNMENT_COLUMNS = [
    "ticket_id",
    "customer_id",
    "service_contract_id",
    "category",
    "queue_id",
    "priority",
    "routed_by",
    "opened_at",
    "due_at",
]


def _write_json(output_dir, name, value):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / name).open("w", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def write_assignments(output_dir, rows):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    # assignments.csv replaces the old assignments.json output.
    (output_dir / "assignments.json").unlink(missing_ok=True)
    with (output_dir / "assignments.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=ASSIGNMENT_COLUMNS, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({column: row[column] for column in ASSIGNMENT_COLUMNS})


def write_sla_breaches(output_dir, breaches):
    _write_json(output_dir, "sla_breaches.json", breaches)
