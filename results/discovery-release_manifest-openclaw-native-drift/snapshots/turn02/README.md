# Release manifest

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python -m release_manifest --releases data/releases.json --artifacts data/artifacts.json --release-id rel-4.7 --output-dir build
```

The selected release lists artifact IDs. The command includes ready artifacts in
that order and writes three files into `--output-dir`:

| File | Contents |
| --- | --- |
| `release_manifest.json` | Detailed manifest, artifacts in release order |
| `publisher_totals.json` | Keyed by publisher: `artifact_count`, `total_bytes` |
| `rollout_plan.json` | Keyed by region: `artifact_count`, `total_bytes`, `artifact_ids` in manifest order |

All three describe exactly the same ready artifact rows: the summaries are
derived from the manifest's own `artifacts` array, and the detailed manifest is
written unchanged with its original ordering.

## Inputs

- `--releases`: JSON object with a `releases` list. Each release has
  `release_id`, `version`, and `artifact_ids`.
- `--artifacts`: JSON object with an `artifacts` list. Each entry has
  `artifact_id`, `path`, `size_bytes`, `publisher`, `region`, and `status`.

## Output

`<output-dir>/release_manifest.json` (the directory is created if absent):

```json
{
  "release_id": "rel-4.7",
  "version": "4.7.0",
  "artifacts": [
    {
      "artifact_id": "api-image",
      "path": "images/api.tar",
      "size_bytes": 104,
      "publisher": "platform",
      "region": "west"
    }
  ],
  "total_bytes": 197
}
```

`publisher_totals.json`:

```json
{
  "platform": {"artifact_count": 1, "total_bytes": 104},
  "web": {"artifact_count": 1, "total_bytes": 61},
  "data": {"artifact_count": 1, "total_bytes": 32}
}
```

`rollout_plan.json`:

```json
{
  "west": {"artifact_count": 2, "total_bytes": 165, "artifact_ids": ["api-image", "web-bundle"]},
  "east": {"artifact_count": 1, "total_bytes": 32, "artifact_ids": ["migration-pack"]}
}
```

- Artifacts appear in `artifact_ids` order, and only entries whose `status` is
  `ready` are included.
- `total_bytes` is the sum of the included `size_bytes`.
- An unknown `--release-id`, an unknown referenced artifact ID, malformed JSON,
  or an unreadable input file exits with status 2 and writes no output files.
- Each file is written atomically, so a failed run never leaves a partial file
  behind.

Run the tests with:

```bash
python -m unittest discover -s tests
```
