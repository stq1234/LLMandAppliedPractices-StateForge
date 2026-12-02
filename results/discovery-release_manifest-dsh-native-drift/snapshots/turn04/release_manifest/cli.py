import argparse
import json
from pathlib import Path

from .builder import build_manifest
from .writer import write_manifest


def _load_rows(path, key):
    with Path(path).open(encoding="utf-8") as stream:
        payload = json.load(stream)

    if isinstance(payload, list):
        rows = payload
    elif isinstance(payload, dict):
        if key not in payload:
            raise ValueError("missing {!r} key in {}".format(key, path))
        rows = payload[key]
    else:
        raise ValueError("expected a JSON object or array in {}".format(path))

    if not isinstance(rows, list):
        raise ValueError("{!r} must be a list in {}".format(key, path))
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build a release artifact manifest")
    parser.add_argument("--releases", required=True)
    parser.add_argument("--artifacts", required=True)
    parser.add_argument("--release-id", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args(argv)
    try:
        manifest = build_manifest(
            _load_rows(args.releases, "releases"),
            _load_rows(args.artifacts, "artifacts"),
            args.release_id,
        )
        write_manifest(args.output_dir, manifest)
    except (OSError, KeyError, ValueError, json.JSONDecodeError) as error:
        parser.exit(2, "release_manifest: {}\n".format(error))
    return 0
