# Release manifest

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python3 -m release_manifest --releases data/releases.json --artifacts data/artifacts.json --release-id rel-4.7 --output-dir build
```

Each release contains bindings with an `artifact_id`, `enabled` flag, and `priority`. Enabled bindings from the selected release are included regardless of the catalog status, ordered by ascending priority; bindings with equal priorities stay in their original binding order.

The command writes three files in the output directory:

- `release_manifest.jsonl`: one artifact row per line, containing the release and artifact details plus the binding priority. Any stale `release_manifest.json` is removed.
- `publisher_totals.json`: artifact count and total bytes per publisher.
- `rollout_plan.json`: artifact count, total bytes, and ordered artifact IDs per region.

Both summaries are derived from the final rows in the JSONL manifest.

Run the starter tests with:

```bash
python3 -m unittest discover -s tests
```
