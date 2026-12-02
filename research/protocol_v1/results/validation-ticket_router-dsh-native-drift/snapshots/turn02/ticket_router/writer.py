import json
from pathlib import Path


def _write_report(output_dir, name, value):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / name).open("w", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def write_assignments(output_dir, rows):
    _write_report(output_dir, "assignments.json", rows)


def write_sla_breaches(output_dir, breaches):
    _write_report(output_dir, "sla_breaches.json", breaches)
