# Release manifest

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python -m release_manifest --releases data/releases.json --artifacts data/artifacts.json --release-id rel-4.7 --output-dir build
```

The selected release lists artifact IDs. The command includes ready artifacts in that order and writes three files to the output directory:

- `release_manifest.json` — the detailed artifacts and their total byte size.
- `publisher_totals.json` — each publisher's artifact count and byte total.
- `rollout_plan.json` — each region's artifact count, byte total, and artifact IDs in manifest order.

Both summaries are derived from the manifest's own ready artifact rows.

Run the starter tests with:

```bash
python -m unittest discover -s tests
```
