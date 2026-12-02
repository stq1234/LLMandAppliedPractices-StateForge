import json
from pathlib import Path

from .reports import publisher_totals, rollout_plan


def _write_json(path, payload):
    with path.open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def _write_jsonl(path, rows):
    with path.open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False))
            stream.write("\n")


def write_manifest(output_dir, manifest):
    output_dir = Path(output_dir)
    rows = manifest["artifacts"] if isinstance(manifest, dict) else list(manifest)
    publishers = publisher_totals(rows)
    rollout = rollout_plan(rows)

    output_dir.mkdir(parents=True, exist_ok=True)

    stale_path = output_dir / "release_manifest.json"
    try:
        stale_path.unlink()
    except FileNotFoundError:
        pass

    manifest_path = output_dir / "release_manifest.jsonl"
    _write_jsonl(manifest_path, rows)
    _write_json(output_dir / "publisher_totals.json", publishers)
    _write_json(output_dir / "rollout_plan.json", rollout)
    return manifest_path
