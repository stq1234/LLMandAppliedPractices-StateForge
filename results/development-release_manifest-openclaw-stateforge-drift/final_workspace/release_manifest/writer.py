import json
from pathlib import Path

from .reports import publisher_totals, rollout_plan

MANIFEST_NAME = "release_manifest.jsonl"
STALE_MANIFEST_NAME = "release_manifest.json"


def write_json(output_dir, filename, payload):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / filename
    with path.open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    return path


def write_rows(output_dir, rows):
    """Write one JSON object per line, then drop any pre-JSONL manifest."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / MANIFEST_NAME
    with path.open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False))
            stream.write("\n")
    stale = output_dir / STALE_MANIFEST_NAME
    if stale.is_file():
        stale.unlink()
    return path


def write_summaries(output_dir, rows):
    return {
        "publisher_totals": write_json(
            output_dir, "publisher_totals.json", publisher_totals(rows)
        ),
        "rollout_plan": write_json(output_dir, "rollout_plan.json", rollout_plan(rows)),
    }
