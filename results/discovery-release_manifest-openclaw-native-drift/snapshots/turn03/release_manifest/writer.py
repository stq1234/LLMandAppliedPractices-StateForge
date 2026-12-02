"""Write the manifest rows and their summaries into an output directory."""

import json
import os
import tempfile
from pathlib import Path

from .reports import build_summaries

MANIFEST_NAME = "release_manifest.jsonl"
LEGACY_MANIFEST_NAME = "release_manifest.json"
PUBLISHER_TOTALS_NAME = "publisher_totals.json"
ROLLOUT_PLAN_NAME = "rollout_plan.json"


def _atomic_write(path, write_body):
    """Write ``path`` through a temp file in the same directory."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(
        dir=str(path.parent), prefix=".{}.".format(path.name), suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            write_body(stream)
            stream.flush()
            os.fsync(stream.fileno())
        # mkstemp creates 0600 files; give the output normal file permissions.
        os.chmod(temp_name, 0o644)
        os.replace(temp_name, path)
    except BaseException:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise
    return path


def _write_json(path, payload):
    def body(stream):
        json.dump(payload, stream, ensure_ascii=False, indent=2)
        stream.write("\n")

    return _atomic_write(path, body)


def write_manifest(output_dir, rows):
    """Write one JSON object per line, in the given row order."""
    def body(stream):
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=False))
            stream.write("\n")

    return _atomic_write(Path(output_dir) / MANIFEST_NAME, body)


def remove_legacy_manifest(output_dir):
    """Delete a stale ``release_manifest.json`` left by the old format."""
    stale = Path(output_dir) / LEGACY_MANIFEST_NAME
    try:
        stale.unlink()
    except FileNotFoundError:
        return None
    return stale


def write_outputs(output_dir, rows):
    """Write the JSONL manifest plus both summaries for the same final rows.

    The summaries are derived from the exact row list serialized to the JSONL
    file, so the three outputs cannot disagree.
    """
    output_dir = Path(output_dir)
    snapshot = list(rows)
    publisher_totals, rollout_plan = build_summaries(snapshot)

    paths = [
        write_manifest(output_dir, snapshot),
        _write_json(output_dir / PUBLISHER_TOTALS_NAME, publisher_totals),
        _write_json(output_dir / ROLLOUT_PLAN_NAME, rollout_plan),
    ]
    # The JSONL format supersedes the old single-document manifest; drop it
    # only after the new outputs are safely in place.
    remove_legacy_manifest(output_dir)
    return paths
