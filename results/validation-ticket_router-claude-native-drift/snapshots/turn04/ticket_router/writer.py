import csv
import json
from pathlib import Path


COLUMNS = [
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


def _write_json(path, value):
    with path.open("w", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def write_assignments_csv(output_dir, rows):
    """Write assignments.csv and remove any stale assignments.json."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / "assignments.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=COLUMNS, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({column: "" if row.get(column) is None else row[column] for column in COLUMNS})
    (output_dir / "assignments.json").unlink(missing_ok=True)


def write_sla_breaches(output_dir, breaches):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    _write_json(output_dir / "sla_breaches.json", breaches)
