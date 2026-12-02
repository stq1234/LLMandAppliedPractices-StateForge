import json
from pathlib import Path


def _ensure(output_dir):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir


def _dump(path, payload):
    with path.open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def write_assignments(output_dir, rows):
    _dump(_ensure(output_dir) / "assignments.json", rows)


def write_sla_breaches(output_dir, breaches):
    _dump(_ensure(output_dir) / "sla_breaches.json", breaches)
