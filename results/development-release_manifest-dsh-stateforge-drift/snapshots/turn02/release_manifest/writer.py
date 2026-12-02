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
    return _write_json(output_dir, "release_manifest.json", manifest)


def write_publisher_totals(output_dir, rows):
    return _write_json(output_dir, "publisher_totals.json", reports.publisher_totals(rows))


def write_rollout_plan(output_dir, rows):
    return _write_json(output_dir, "rollout_plan.json", reports.rollout_plan(rows))


def write_summaries(output_dir, manifest):
    """Write both summaries from the manifest's own ready artifact rows."""
    rows = manifest["artifacts"]
    return {
        "publisher_totals": write_publisher_totals(output_dir, rows),
        "rollout_plan": write_rollout_plan(output_dir, rows),
    }
