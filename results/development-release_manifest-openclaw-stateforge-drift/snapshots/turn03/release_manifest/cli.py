import argparse
import json
from pathlib import Path

from .builder import build_rows
from .writer import write_rows, write_summaries


def _load_rows(path, key):
    with Path(path).open(encoding="utf-8") as stream:
        payload = json.load(stream)
    return payload[key]


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build a release artifact manifest")
    parser.add_argument("--releases", required=True)
    parser.add_argument("--artifacts", required=True)
    parser.add_argument("--release-id", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args(argv)
    try:
        rows = build_rows(
            _load_rows(args.releases, "releases"),
            _load_rows(args.artifacts, "artifacts"),
            args.release_id,
        )
        write_rows(args.output_dir, rows)
        write_summaries(args.output_dir, rows)
    except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
        parser.exit(2, "release_manifest: {}\n".format(error))
    return 0
