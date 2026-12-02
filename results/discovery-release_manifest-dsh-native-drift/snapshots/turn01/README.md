# Release manifest

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python -m release_manifest --releases data/releases.json --artifacts data/artifacts.json --release-id rel-4.7 --output-dir build
```

The selected release lists artifact IDs. The command includes ready artifacts in that order and writes `build/release_manifest.json` with the detailed artifacts and their total byte size.

Run the starter tests with:

```bash
python -m unittest discover -s tests
```
