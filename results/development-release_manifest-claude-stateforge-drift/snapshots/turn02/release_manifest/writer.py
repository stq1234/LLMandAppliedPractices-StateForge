import json
from pathlib import Path


def _write_json(path, payload):
    with path.open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    return path


def write_manifest(output_dir, manifest):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    return _write_json(output_dir / "release_manifest.json", manifest)


def write_summaries(output_dir, publisher_totals, rollout_plan):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    _write_json(output_dir / "publisher_totals.json", publisher_totals)
    return _write_json(output_dir / "rollout_plan.json", rollout_plan)
