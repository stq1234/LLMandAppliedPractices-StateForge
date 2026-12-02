import json
from pathlib import Path

MANIFEST_NAME = "release_manifest.jsonl"
STALE_MANIFEST_NAME = "release_manifest.json"


def _write_json(output_dir, name, payload):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / name
    with path.open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    return path


def write_manifest(output_dir, rows):
    """Write one JSON object per artifact row and drop the stale JSON manifest."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    stale = output_dir / STALE_MANIFEST_NAME
    stale.unlink(missing_ok=True)
    path = output_dir / MANIFEST_NAME
    with path.open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False))
            stream.write("\n")
    return path


def write_summaries(output_dir, publisher_totals, rollout_plan):
    """Write both summaries; each maps a key to its aggregate entry."""
    return [
        _write_json(output_dir, "publisher_totals.json", publisher_totals),
        _write_json(output_dir, "rollout_plan.json", rollout_plan),
    ]
