import json
from pathlib import Path


def write_document(output_dir, filename, document):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / filename
    with path.open("w", encoding="utf-8") as stream:
        json.dump(document, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    return path


def write_manifest(output_dir, manifest):
    return write_document(output_dir, "release_manifest.json", manifest)


def write_publisher_totals(output_dir, totals):
    return write_document(output_dir, "publisher_totals.json", totals)


def write_rollout_plan(output_dir, plan):
    return write_document(output_dir, "rollout_plan.json", plan)
