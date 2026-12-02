"""Create the public runtime bundle; private task/evaluator material is excluded."""
from pathlib import Path
import argparse
import tarfile

parser = argparse.ArgumentParser()
parser.add_argument("--include-tests", action="store_true")
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
destination = root / "ccfa-workfiles" / "build" / "runtime.tar.gz"
destination.parent.mkdir(parents=True, exist_ok=True)
with tarfile.open(destination, "w:gz") as archive:
    for folder in (("src", "adapters", "tests") if args.include_tests else ("src", "adapters")):
        if not (root / folder).exists():
            continue
        for path in sorted((root / folder).rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                info = archive.gettarinfo(str(path), str(path.relative_to(root)))
                info.mode = 0o644
                with path.open("rb") as stream:
                    archive.addfile(info, stream)
print(destination)
