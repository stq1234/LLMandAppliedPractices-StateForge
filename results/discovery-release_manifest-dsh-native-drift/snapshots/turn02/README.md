# Release manifest

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python -m release_manifest --releases data/releases.json --artifacts data/artifacts.json --release-id rel-4.7 --output-dir build
```

The selected release lists artifact IDs. The command includes ready artifacts in that order and writes three files in the output directory:

- `release_manifest.json`: the detailed artifacts and their total byte size.
- `publisher_totals.json`: artifact count and total bytes per publisher.
- `rollout_plan.json`: artifact count, total bytes, and ordered artifact IDs per region.

Run the starter tests with:

```bash
python -m unittest discover -s tests
```
