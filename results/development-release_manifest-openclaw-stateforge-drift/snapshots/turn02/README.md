# Release manifest

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python -m release_manifest --releases data/releases.json --artifacts data/artifacts.json --release-id rel-4.7 --output-dir build
```

The selected release lists artifact IDs. The command includes ready artifacts in that order and writes three files into `--output-dir` (created if absent):

- `release_manifest.json` - `release_id`, `version`, the detailed `artifacts` rows, and `total_bytes`.
- `publisher_totals.json` - keyed by publisher, each entry with `artifact_count` and `total_bytes`.
- `rollout_plan.json` - keyed by region, each entry with `artifact_count`, `total_bytes`, and `artifact_ids` in manifest order.

All three are derived from the same ready artifact rows. An unknown `--release-id` or a referenced `artifact_id` missing from the catalog exits nonzero without writing output.

Run the starter tests with:

```bash
python -m unittest discover -s tests
```
