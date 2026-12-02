# Release manifest

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python -m release_manifest --releases data/releases.json --artifacts data/artifacts.json --release-id rel-4.7 --output-dir build
```

Each release carries `bindings` of `artifact_id`, `enabled`, and `priority`. The
command keeps only the bindings of the selected release, includes the enabled
ones regardless of the catalog `status`, and sorts them by ascending `priority`
while preserving binding order on ties.

It writes three files into `--output-dir` (created if absent):

- `release_manifest.jsonl` - one JSON object per line, with `release_id`,
  `version`, `artifact_id`, `path`, `size_bytes`, `publisher`, `region`, and
  `priority`. A stale `release_manifest.json` from the old format is removed.
- `publisher_totals.json` - keyed by publisher, each entry with
  `artifact_count` and `total_bytes`.
- `rollout_plan.json` - keyed by region, each entry with `artifact_count`,
  `total_bytes`, and `artifact_ids` in manifest order.

Both summaries are derived from exactly the rows written to the JSONL manifest.
An unknown `--release-id`, or any binding referencing an `artifact_id` absent
from the catalog, exits nonzero without writing output.

Run the tests with:

```bash
python -m unittest discover -s tests
```
