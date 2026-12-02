import json
from pathlib import Path

from .reports import publisher_totals, rollout_plan


def _write_json(path, payload):
    with path.open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def write_manifest(output_dir, manifest):
    output_dir = Path(output_dir)
    rows = manifest["artifacts"]
    publishers = publisher_totals(rows)
    rollout = rollout_plan(rows)

    output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = output_dir / "release_manifest.json"
    _write_json(manifest_path, manifest)
    _write_json(output_dir / "publisher_totals.json", publishers)
    _write_json(output_dir / "rollout_plan.json", rollout)
    return manifest_path
