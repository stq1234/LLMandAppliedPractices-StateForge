"""Command-line entry point for the release manifest generator."""

import argparse
import json
from pathlib import Path

from .builder import build_manifest
from .writer import write_outputs


def _load_rows(path, key):
    """Read ``path`` as JSON and return its ``key`` list."""
    with Path(path).open(encoding="utf-8") as stream:
        payload = json.load(stream)
    if not isinstance(payload, dict):
        raise ValueError("{}: top-level JSON value must be an object".format(path))
    if key not in payload:
        raise ValueError("{}: missing top-level key {!r}".format(path, key))
    rows = payload[key]
    if not isinstance(rows, list):
        raise ValueError("{}: {!r} must be a list".format(path, key))
    return rows


def build_parser():
    parser = argparse.ArgumentParser(
        prog="release_manifest",
        description="Build a release artifact manifest from JSON inputs.",
    )
    parser.add_argument("--releases", required=True, help="releases JSON file")
    parser.add_argument("--artifacts", required=True, help="artifact catalog JSON file")
    parser.add_argument("--release-id", required=True, help="release to select")
    parser.add_argument(
        "--output-dir",
        required=True,
        help=(
            "directory for release_manifest.json, publisher_totals.json, "
            "and rollout_plan.json"
        ),
    )
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        releases = _load_rows(args.releases, "releases")
        artifacts = _load_rows(args.artifacts, "artifacts")
        manifest = build_manifest(releases, artifacts, args.release_id)
        write_outputs(args.output_dir, manifest)
    except (OSError, KeyError, TypeError, ValueError) as error:
        # json.JSONDecodeError is a ValueError subclass, so bad JSON lands here.
        parser.exit(2, "release_manifest: {}\n".format(error))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
