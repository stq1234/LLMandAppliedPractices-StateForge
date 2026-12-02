# Release manifest

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python3 -m release_manifest --releases data/releases.json --artifacts data/artifacts.json --release-id rel-4.7 --output-dir build
```

The selected release contains `bindings` with `artifact_id`, `enabled`, and `priority`. The command includes enabled bindings regardless of catalog status, sorts them by ascending priority, and keeps release binding order for ties. It writes three files to the output directory:

- `release_manifest.jsonl` — one JSON object per line, each containing `release_id`, `version`, `artifact_id`, `path`, `size_bytes`, `publisher`, `region`, and `priority`. A stale `release_manifest.json` is removed.
- `publisher_totals.json` — each publisher's artifact count and byte total.
- `rollout_plan.json` — each region's artifact count, byte total, and artifact IDs in final row order.

Both summaries are derived from exactly the rows written to `release_manifest.jsonl`.

Run the tests with:

```bash
python3 -m unittest discover -s tests
```
