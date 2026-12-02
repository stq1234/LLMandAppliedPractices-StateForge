# Release manifest

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python -m release_manifest --releases data/releases.json --artifacts data/artifacts.json --release-id rel-4.7 --output-dir build
```

Each release contains `bindings` with `artifact_id`, `enabled`, and `priority`. Enabled bindings are included regardless of the catalog artifact's status, then sorted by ascending priority with binding order preserved on ties. Every referenced `artifact_id` must exist in the catalog, even on disabled bindings.

Output written to `--output-dir`:

- `release_manifest.jsonl` — one artifact row per line with `release_id`, `version`, `artifact_id`, `path`, `size_bytes`, `publisher`, `region`, and `priority`.
- `publisher_totals.json` — keyed by publisher with `artifact_count` and `total_bytes`.
- `rollout_plan.json` — keyed by region with `artifact_count`, `total_bytes`, and `artifact_ids` in manifest order.

Both summaries are derived from the exact rows written to the JSONL manifest. A stale `release_manifest.json` is removed when the new format is written.

Run the tests with:

```bash
python -m unittest discover -s tests
```
