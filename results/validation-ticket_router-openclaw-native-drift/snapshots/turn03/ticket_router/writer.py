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


def _ensure(output_dir):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir


def _dump(path, payload):
    with path.open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def _remove(path):
    try:
        path.unlink()
    except FileNotFoundError:
        pass


def write_assignments(output_dir, rows):
    """Write assignments.csv, dropping any assignments.json left by older runs."""
    output_dir = _ensure(output_dir)
    _remove(output_dir / "assignments.json")
    with (output_dir / "assignments.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow({column: row[column] for column in COLUMNS})


def write_sla_breaches(output_dir, breaches):
    _dump(_ensure(output_dir) / "sla_breaches.json", breaches)
