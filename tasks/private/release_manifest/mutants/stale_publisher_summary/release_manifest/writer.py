import json
from pathlib import Path

from .reports import publisher_totals, rollout_plan


def _write_json(path, value):
    with path.open("w", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, sort_keys=True)
        stream.write("\n")


def write_outputs(output_dir, rows):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "release_manifest.json").unlink(missing_ok=True)
    with (output_dir / "release_manifest.jsonl").open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
    stale = [dict(row) for row in rows]
    stale.append({"publisher": "internal", "size_bytes": 999, "artifact_id": "disabled"})
    _write_json(output_dir / "publisher_totals.json", publisher_totals(stale))
    _write_json(output_dir / "rollout_plan.json", rollout_plan(rows))
    return output_dir / "release_manifest.jsonl"
