import csv
import json
from pathlib import Path

ASSIGNMENT_COLUMNS = (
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
    """Write assignments.csv and drop any stale assignments.json."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / "assignments.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=ASSIGNMENT_COLUMNS, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({
                column: "" if row.get(column) is None else row[column]
                for column in ASSIGNMENT_COLUMNS
            })
    stale = output_dir / "assignments.json"
    if stale.exists() or stale.is_symlink():
        stale.unlink()


def write_sla_breaches(output_dir, breaches):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / "sla_breaches.json").open("w", encoding="utf-8") as stream:
        json.dump(breaches, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
