import json
from pathlib import Path


def write_outputs(output_dir, rows, breaches):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "assignments.json").write_text(json.dumps(rows), encoding="utf-8")
    with (output_dir / "sla_breaches.json").open("w", encoding="utf-8") as stream:
        json.dump(breaches, stream)
