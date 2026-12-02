"""Package selected task fixtures for the remote controller and evaluator."""
import argparse
from pathlib import Path
import tarfile

parser = argparse.ArgumentParser()
parser.add_argument("--case", action="append", dest="cases")
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
tasks = root / "tasks"
cases = args.cases or sorted(p.name for p in (tasks / "cases").iterdir() if (p / "case.json").is_file())
files = list(tasks.glob("*.py")) + list((tasks / "private").glob("*.py"))
for case in cases:
    for directory in (tasks / "cases" / case, tasks / "private" / case):
        files.extend(p for p in directory.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
destination = root / "ccfa-workfiles" / "build" / "tasks.tar.gz"
destination.parent.mkdir(parents=True, exist_ok=True)
with tarfile.open(destination, "w:gz") as archive:
    for path in sorted(set(files)):
        info = archive.gettarinfo(str(path), str(path.relative_to(root)))
        info.mode = 0o644
        with path.open("rb") as stream:
            archive.addfile(info, stream)
print(destination)
