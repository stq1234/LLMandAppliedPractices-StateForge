import csv
import json
from pathlib import Path


FIELDS = ["ticket_id", "customer_id", "service_contract_id", "category", "queue_id", "priority", "routed_by", "opened_at", "due_at"]


def write_outputs(output_dir, rows, breaches):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "assignments.json").unlink(missing_ok=True)
    with (output_dir / "assignments.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    with (output_dir / "sla_breaches.json").open("w", encoding="utf-8") as stream:
        json.dump(breaches, stream, ensure_ascii=False, indent=2, sort_keys=True)
        stream.write("\n")
