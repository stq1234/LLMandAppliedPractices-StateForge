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


def _write_json(output_dir, name, payload):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / name).open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def write_assignments(output_dir, rows):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # assignments.csv replaced assignments.json; do not leave a stale report.
    try:
        (output_dir / "assignments.json").unlink()
    except FileNotFoundError:
        pass

    with (output_dir / "assignments.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=ASSIGNMENT_COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow({
                column: "" if row.get(column) is None else row.get(column)
                for column in ASSIGNMENT_COLUMNS
            })


def write_sla_breaches(output_dir, breaches):
    _write_json(output_dir, "sla_breaches.json", breaches)
