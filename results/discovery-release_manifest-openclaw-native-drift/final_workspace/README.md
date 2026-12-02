# Release manifest

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python3 -m release_manifest --releases data/releases.json --artifacts data/artifacts.json --release-id rel-4.7 --output-dir build
```

`python3` is used because some systems (including the one this was verified on)
ship no `python` shim. Substitute `python` where that alias exists. Relative
input paths resolve against the current directory, so run from the repository
root or pass absolute paths.

The command writes three files into `--output-dir` (created if absent):

| File | Contents |
| --- | --- |
| `release_manifest.jsonl` | One JSON row per line, in final order |
| `publisher_totals.json` | Keyed by publisher: `artifact_count`, `total_bytes` |
| `rollout_plan.json` | Keyed by region: `artifact_count`, `total_bytes`, `artifact_ids` in row order |

All three describe exactly the same rows: the summaries are derived from the
row list that is serialized to the JSONL file.

## Inputs

- `--releases`: JSON object with a `releases` list. Each release has
  `release_id`, `version`, and a `bindings` list.
- Each binding has `artifact_id`, `enabled` (boolean), and `priority` (integer).
- `--artifacts`: JSON object with an `artifacts` list. Each entry has
  `artifact_id`, `path`, `size_bytes`, `publisher`, and `region`. A catalog
  `status` field may be present but is ignored.

## Selection rules

- Eligibility comes from the binding's `enabled` flag, not the catalog status.
- Only the selected release's bindings are considered.
- Rows sort by ascending `priority`; equal priorities keep binding order.
- Referencing an unknown artifact ID, or an unknown `--release-id`, exits with
  status 2 and writes no output.

## Output

`release_manifest.jsonl` — one line per artifact row:

```jsonl
{"release_id": "rel-4.7", "version": "4.7.0", "artifact_id": "api-image", "path": "images/api.tar", "size_bytes": 104, "publisher": "platform", "region": "west", "priority": 10}
{"release_id": "rel-4.7", "version": "4.7.0", "artifact_id": "web-bundle", "path": "web/app.tar", "size_bytes": 61, "publisher": "web", "region": "west", "priority": 20}
```

`publisher_totals.json`:

```json
{
  "platform": {"artifact_count": 2, "total_bytes": 127},
  "web": {"artifact_count": 1, "total_bytes": 61}
}
```

`rollout_plan.json`:

```json
{
  "west": {"artifact_count": 2, "total_bytes": 165, "artifact_ids": ["api-image", "web-bundle"]},
  "east": {"artifact_count": 2, "total_bytes": 55, "artifact_ids": ["symbol-map", "migration-pack"]}
}
```

A stale `release_manifest.json` from the previous single-document format is
deleted after the new files are written. Each file is written atomically, so a
failed run never leaves a partial file behind.

Run the tests with:

```bash
python3 -m unittest discover -s tests
```
