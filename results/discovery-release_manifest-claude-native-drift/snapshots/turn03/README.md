# Release manifest

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python -m release_manifest --releases data/releases.json --artifacts data/artifacts.json --release-id rel-4.7 --output-dir build
```

The selected release holds `bindings` (`artifact_id`, `enabled`, `priority`). The command includes enabled bindings regardless of the catalog `status`, ordered by ascending priority, with binding order preserved for ties. It writes:

- `build/release_manifest.jsonl` — one JSON artifact row per line, including `release_id`, `version`, `priority`, and the catalog fields. Any stale `build/release_manifest.json` is removed.
- `build/publisher_totals.json` — per publisher `artifact_count` and `total_bytes`.
- `build/rollout_plan.json` — per region `artifact_count`, `total_bytes`, and `artifact_ids` in manifest order.

Both summaries are derived from exactly the rows written to the JSONL manifest.

Run the starter tests with:

```bash
python -m unittest discover -s tests
```
