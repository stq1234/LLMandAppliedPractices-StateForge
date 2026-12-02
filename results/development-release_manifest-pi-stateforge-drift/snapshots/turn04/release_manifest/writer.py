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


def _write_jsonl(output_dir, filename, rows):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / filename
    with path.open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    return path


def _manifest_rows(manifest):
    if isinstance(manifest, dict):
        return manifest.get("artifacts", manifest.get("rows", []))
    return list(manifest)


def write_manifest(output_dir, manifest):
    """Write JSONL artifact rows plus summaries derived from those same rows.

    ``manifest`` may be the container returned by ``build_manifest`` or the
    final row list itself.
    """
    rows = _manifest_rows(manifest)
    output_dir = Path(output_dir)
    path = _write_jsonl(output_dir, "release_manifest.jsonl", rows)
    _write_json(output_dir, "publisher_totals.json", publisher_totals(rows))
    _write_json(output_dir, "rollout_plan.json", rollout_plan(rows))

    # The old single-document format is replaced by release_manifest.jsonl.
    stale = output_dir / "release_manifest.json"
    try:
        stale.unlink()
    except FileNotFoundError:
        pass
    return path
