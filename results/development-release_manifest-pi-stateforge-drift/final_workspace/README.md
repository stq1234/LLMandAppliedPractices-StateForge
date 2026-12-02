# Release manifest

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python3 -m release_manifest --releases data/releases.json --artifacts data/artifacts.json --release-id rel-4.7 --output-dir build
```

Each release contains bindings with `artifact_id`, `enabled`, and `priority`. The command selects the requested release, includes its enabled bindings regardless of catalog status, sorts them by ascending priority (stable on ties), and writes:

- `build/release_manifest.jsonl` with one artifact row per line containing `release_id`, `version`, `artifact_id`, `path`, `size_bytes`, `publisher`, `region`, and `priority`.
- `build/publisher_totals.json` keyed by publisher, with `artifact_count` and `total_bytes`.
- `build/rollout_plan.json` keyed by region, with `artifact_count`, `total_bytes`, and `artifact_ids` in final JSONL row order.

Both summaries are derived from the same final rows as `release_manifest.jsonl`. Any stale `build/release_manifest.json` is removed.

Run the starter tests with:

```bash
python3 -m unittest discover -s tests
```
