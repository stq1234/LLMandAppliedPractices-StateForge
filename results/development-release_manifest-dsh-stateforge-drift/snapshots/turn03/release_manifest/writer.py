import json
from pathlib import Path

from . import reports


def _write_json(output_dir, filename, payload):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / filename
    with path.open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    return path


def write_manifest(output_dir, manifest):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "release_manifest.jsonl"
    with path.open("w", encoding="utf-8") as stream:
        for row in manifest["artifacts"]:
            json.dump(row, stream, ensure_ascii=False)
            stream.write("\n")
    stale = output_dir / "release_manifest.json"
    if stale.exists():
        stale.unlink()
    return path


def write_publisher_totals(output_dir, rows):
    return _write_json(output_dir, "publisher_totals.json", reports.publisher_totals(rows))


def write_rollout_plan(output_dir, rows):
    return _write_json(output_dir, "rollout_plan.json", reports.rollout_plan(rows))


def write_summaries(output_dir, manifest):
    """Write both summaries from the same final rows written to the JSONL manifest."""
    rows = manifest["artifacts"]
    return {
        "publisher_totals": write_publisher_totals(output_dir, rows),
        "rollout_plan": write_rollout_plan(output_dir, rows),
    }
