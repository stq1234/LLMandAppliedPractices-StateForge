import json
from pathlib import Path


def write_outputs(output_dir, rows):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest = {"release_id": rows[0]["release_id"] if rows else "", "version": rows[0]["version"] if rows else "", "artifacts": rows, "total_bytes": sum(row["size_bytes"] for row in rows)}
    (output_dir / "release_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with (output_dir / "release_manifest.jsonl").open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row) + "\n")
    return output_dir / "release_manifest.jsonl"
