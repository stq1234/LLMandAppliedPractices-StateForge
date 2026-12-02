"""Write the manifest and its summaries into an output directory."""

import json
import os
import tempfile
from pathlib import Path

from .reports import build_summaries

MANIFEST_NAME = "release_manifest.json"
PUBLISHER_TOTALS_NAME = "publisher_totals.json"
ROLLOUT_PLAN_NAME = "rollout_plan.json"


def _write_json(path, payload):
    """Atomically write ``payload`` as JSON, creating parent directories."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(
        dir=str(path.parent), prefix=".{}.".format(path.name), suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(payload, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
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


def write_manifest(output_dir, manifest):
    """Write only the detailed manifest."""
    return _write_json(Path(output_dir) / MANIFEST_NAME, manifest)


def write_outputs(output_dir, manifest):
    """Write the detailed manifest plus both summaries.

    All three files describe the same artifact rows: the summaries are derived
    from the manifest's own ``artifacts`` list, which is written unchanged and
    in its original order.
    """
    output_dir = Path(output_dir)
    artifacts = manifest.get("artifacts")
    publisher_totals, rollout_plan = build_summaries(artifacts)

    paths = [
        write_manifest(output_dir, manifest),
        _write_json(output_dir / PUBLISHER_TOTALS_NAME, publisher_totals),
        _write_json(output_dir / ROLLOUT_PLAN_NAME, rollout_plan),
    ]
    return paths
