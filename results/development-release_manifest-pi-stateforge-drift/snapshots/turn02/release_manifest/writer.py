import json
from pathlib import Path

from .reports import publisher_totals, rollout_plan


def _write_json(output_dir, filename, payload):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / filename
    with path.open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    return path


def write_manifest(output_dir, manifest):
    """Write the detailed manifest and both summaries derived from its rows."""
    path = _write_json(output_dir, "release_manifest.json", manifest)
    rows = manifest["artifacts"]
    _write_json(output_dir, "publisher_totals.json", publisher_totals(rows))
    _write_json(output_dir, "rollout_plan.json", rollout_plan(rows))
    return path
