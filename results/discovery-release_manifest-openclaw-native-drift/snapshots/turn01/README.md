# Release manifest

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python -m release_manifest --releases data/releases.json --artifacts data/artifacts.json --release-id rel-4.7 --output-dir build
```

The selected release lists artifact IDs. The command includes ready artifacts in
that order and writes `build/release_manifest.json`.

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

- Artifacts appear in `artifact_ids` order, and only entries whose `status` is
  `ready` are included.
- `total_bytes` is the sum of the included `size_bytes`.
- An unknown `--release-id`, an unknown referenced artifact ID, malformed JSON,
  or an unreadable input file exits with status 2 and writes no manifest.
- The manifest is written atomically, so a failed run never leaves a partial
  file behind.

Run the tests with:

```bash
python -m unittest discover -s tests
```
