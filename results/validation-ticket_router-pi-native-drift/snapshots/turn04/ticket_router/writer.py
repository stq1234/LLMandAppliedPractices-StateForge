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


def _write_json(output_dir, filename, value):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / filename).open("w", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def write_assignments(output_dir, rows):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / "assignments.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=ASSIGNMENT_FIELDS, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field) for field in ASSIGNMENT_FIELDS})

    stale_path = output_dir / "assignments.json"
    try:
        stale_path.unlink()
    except FileNotFoundError:
        pass


def write_sla_breaches(output_dir, breaches):
    _write_json(output_dir, "sla_breaches.json", breaches)
