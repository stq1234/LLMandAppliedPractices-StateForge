# Release manifest

This Python 3 package uses only the standard library. Build the selected release from its binding records:

```bash
python -m release_manifest --releases data/releases.json --artifacts data/artifacts.json --release-id rel-4.8 --output-dir build
```

The command writes priority-ordered `release_manifest.jsonl`, publisher totals, and a regional rollout plan. Enabled bindings are resolved within the selected release.
