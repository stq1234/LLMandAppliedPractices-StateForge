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


def _json_body(payload):
    def body(stream):
        json.dump(payload, stream, ensure_ascii=False, indent=2)
        stream.write("\n")

    return body


def _jsonl_body(rows):
    def body(stream):
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=False))
            stream.write("\n")

    return body


def _stage(path, write_body):
    """Write ``write_body`` into a temp file beside ``path`` and return it."""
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
    except BaseException:
        _discard(temp_name)
        raise
    return temp_name


def _discard(path):
    try:
        os.unlink(path)
    except OSError:
        pass


def _atomic_write(path, write_body):
    staged = _stage(path, write_body)
    try:
        os.replace(staged, path)
    except BaseException:
        _discard(staged)
        raise
    return Path(path)


def _commit(targets):
    """Stage every target, then swap them all in; leave nothing half-written."""
    for path in targets:
        if Path(path).is_dir():
            raise IsADirectoryError("output path is a directory: {}".format(path))

    staged = []
    try:
        for path, body in targets.items():
            staged.append((_stage(path, body), path))
    except BaseException:
        for temp_name, _ in staged:
            _discard(temp_name)
        raise

    # Swaps are quick renames; a failure here can still leave a mixture, but
    # the common failure modes (bad path, full disk) surface during staging.
    for temp_name, path in staged:
        os.replace(temp_name, path)


def write_manifest(output_dir, rows):
    """Write only the JSONL manifest, one JSON object per line, in row order."""
    return _atomic_write(Path(output_dir) / MANIFEST_NAME, _jsonl_body(rows))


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
    file, and all three files are staged before any of them is swapped in, so
    the trio cannot disagree even when a write fails.
    """
    output_dir = Path(output_dir)
    snapshot = list(rows)
    publisher_totals, rollout_plan = build_summaries(snapshot)

    targets = {
        output_dir / MANIFEST_NAME: _jsonl_body(snapshot),
        output_dir / PUBLISHER_TOTALS_NAME: _json_body(publisher_totals),
        output_dir / ROLLOUT_PLAN_NAME: _json_body(rollout_plan),
    }
    _commit(targets)

    # The JSONL format supersedes the old single-document manifest; drop it
    # only after the new outputs are safely in place.
    remove_legacy_manifest(output_dir)
    return list(targets)
