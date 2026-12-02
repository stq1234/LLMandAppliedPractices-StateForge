# Release manifest

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python3 -m release_manifest --releases data/releases.json --artifacts data/artifacts.json --release-id rel-4.7 --output-dir build
```

Each release contains bindings with an artifact ID, enabled flag, and priority. The command includes enabled bindings regardless of the catalog status, orders them by ascending priority while preserving binding order on ties, and writes:

- `build/release_manifest.jsonl` — one artifact row per line
- `build/publisher_totals.json` — publisher summaries
- `build/rollout_plan.json` — region summaries in final manifest order

Any obsolete `build/release_manifest.json` is removed.

Run the tests with:

```bash
python3 -m unittest discover -s tests
```
