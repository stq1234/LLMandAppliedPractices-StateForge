import json
from pathlib import Path

from .reports import publisher_totals, rollout_plan


def write_json(output_dir, filename, payload):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / filename
    with path.open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    return path


def write_manifest(output_dir, manifest):
    return write_json(output_dir, "release_manifest.json", manifest)


def write_summaries(output_dir, manifest):
    rows = manifest["artifacts"]
    return {
        "publisher_totals": write_json(
            output_dir, "publisher_totals.json", publisher_totals(rows)
        ),
        "rollout_plan": write_json(output_dir, "rollout_plan.json", rollout_plan(rows)),
    }
