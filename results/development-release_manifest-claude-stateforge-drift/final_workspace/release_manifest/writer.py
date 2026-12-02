import json
from pathlib import Path

MANIFEST_NAME = "release_manifest.jsonl"
STALE_MANIFEST_NAME = "release_manifest.json"


def _write_json(path, payload):
    with path.open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    return path


def write_manifest(output_dir, rows):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    stale = output_dir / STALE_MANIFEST_NAME
    try:
        stale.unlink()
    except FileNotFoundError:
        pass
    path = output_dir / MANIFEST_NAME
    with path.open("w", encoding="utf-8") as stream:
        for row in rows:
            json.dump(row, stream, ensure_ascii=False)
            stream.write("\n")
    return path


def write_summaries(output_dir, publisher_totals, rollout_plan):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    _write_json(output_dir / "publisher_totals.json", publisher_totals)
    return _write_json(output_dir / "rollout_plan.json", rollout_plan)
