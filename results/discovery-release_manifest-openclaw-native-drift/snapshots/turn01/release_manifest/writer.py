"""Write a manifest to <output-dir>/release_manifest.json."""

import json
import os
import tempfile
from pathlib import Path


def write_manifest(output_dir, manifest):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "release_manifest.json"

    # Write through a temporary file in the same directory so a crash never
    # leaves a truncated manifest behind.
    fd, temp_name = tempfile.mkstemp(
        dir=str(output_dir), prefix=".release_manifest.", suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(manifest, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        # mkstemp creates 0600 files; give the manifest normal file permissions.
        os.chmod(temp_name, 0o644)
        os.replace(temp_name, path)
    except BaseException:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise
    return path
