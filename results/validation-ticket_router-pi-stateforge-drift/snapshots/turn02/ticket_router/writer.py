import json
from pathlib import Path


def write_assignments(output_dir, rows):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / "assignments.json").open("w", encoding="utf-8") as stream:
        json.dump(rows, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def write_sla_breaches(output_dir, breaches):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / "sla_breaches.json").open("w", encoding="utf-8") as stream:
        json.dump(breaches, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
