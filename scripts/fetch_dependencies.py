"""Fetch pinned public distributions locally; never installs or runs a harness."""
import argparse
import hashlib
import json
from pathlib import Path
import urllib.request


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def main():
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser()
    parser.add_argument("--include-source", action="store_true", help="Also retrieve source archives used for code-path inspection")
    args = parser.parse_args()
    manifest = json.loads((root / "dependencies.lock.json").read_text(encoding="utf-8"))
    destination = root / "downloads"
    destination.mkdir(exist_ok=True)
    for item in manifest["files"]:
        if item["kind"] == "source" and not args.include_source:
            continue
        path = destination / item["filename"]
        if path.exists():
            if digest(path) != item["sha256"]:
                raise SystemExit(f"Existing file does not match the pinned digest: {path.name}")
            print(f"Verified {path.name}")
            continue
        pending = path.with_suffix(path.suffix + ".partial")
        try:
            request = urllib.request.Request(item["url"], headers={"User-Agent":"StateForge-reproduction"})
            with urllib.request.urlopen(request) as response, pending.open("wb") as stream:
                while chunk := response.read(1024 * 1024):
                    stream.write(chunk)
            if digest(pending) != item["sha256"]:
                raise SystemExit(f"Downloaded bytes differ from the pinned distribution: {path.name}")
            pending.replace(path)
        finally:
            pending.unlink(missing_ok=True)
        print(f"Downloaded and verified {path.name}")


if __name__ == "__main__":
    main()
