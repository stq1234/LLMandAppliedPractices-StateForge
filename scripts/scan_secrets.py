"""Scan intended publication files without displaying credential values.

The exact private key is entered through getpass and exists only in memory.
Archives used as experiment evidence and OOXML documents are inspected inside.
"""
import argparse
import getpass
import gzip
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile
from zipfile import ZipFile, is_zipfile


EXCLUDED = {".git", "node_modules", "__pycache__", ".venv"}
ROOT_EXCLUDED = {"downloads", "vendor", "ccfa-workfiles", "runtime", "workspaces"}
TOKEN = re.compile(rb"(?<![A-Za-z0-9])sk-[A-Za-z0-9_-]{20,}")


def inspect_bytes(data, label, needles):
    findings = []
    if any(needle in data for needle in needles):
        findings.append({"path":label, "kind":"exact_private_key"})
    if TOKEN.search(data):
        findings.append({"path":label, "kind":"key_shaped_value"})
    return findings


def inspect_file(path, label, needles):
    if path.is_symlink():
        return inspect_bytes(os.readlink(path).encode("utf-8"), label + "::link", needles)
    findings = inspect_bytes(path.read_bytes(), label, needles)
    if is_zipfile(path):
        with ZipFile(path) as archive:
            for name in archive.namelist():
                if not name.endswith("/"):
                    findings.extend(inspect_bytes(archive.read(name), label + "::" + name, needles))
    elif path.name.endswith((".tar.gz", ".tgz", ".tar")):
        with tarfile.open(path, "r:*") as archive:
            for member in archive:
                if member.isfile():
                    with archive.extractfile(member) as stream:
                        findings.extend(inspect_bytes(stream.read(), label + "::" + member.name, needles))
    elif path.name.endswith((".zst", ".zstd")):
        import zstandard
        with path.open("rb") as stream, zstandard.ZstdDecompressor().stream_reader(stream) as decoded:
            findings.extend(inspect_bytes(decoded.read(), label + "::decompressed", needles))
    elif path.name.endswith(".gz"):
        with gzip.open(path, "rb") as stream:
            findings.extend(inspect_bytes(stream.read(), label + "::decompressed", needles))
    return findings


def main():
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=root)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--patterns-only", action="store_true")
    parser.add_argument("--staged", action="store_true", help="Scan the Git index file set; require unchanged working copies")
    args = parser.parse_args()
    secret = "" if args.patterns_only else getpass.getpass("Exact API key to check (memory only): ")
    if not args.patterns_only and not secret:
        raise SystemExit("An empty key cannot be checked")
    needles = [] if not secret else [secret.encode("utf-8"), secret.encode("utf-16-le"), secret.encode("utf-16-be")]
    findings, checked = [], 0
    paths = []
    if args.staged:
        subprocess.run(["git", "-C", str(args.root), "diff", "--quiet"], check=True)
        output = subprocess.check_output(["git", "-C", str(args.root), "ls-files", "--cached", "-z"])
        paths = [args.root / name.decode("utf-8") for name in output.split(b"\0") if name]
        if not paths:
            raise SystemExit("The Git index has no publication files")
    else:
        for directory, subdirectories, filenames in os.walk(args.root):
            excluded = EXCLUDED | (ROOT_EXCLUDED if Path(directory).resolve() == args.root.resolve() else set())
            subdirectories[:] = sorted(name for name in subdirectories if name not in excluded)
            paths.extend(Path(directory) / name for name in sorted(filenames))
    for path in paths:
        relative = path.relative_to(args.root)
        if args.output and path.resolve() == args.output.resolve():
            continue
        findings.extend(inspect_file(path, relative.as_posix(), needles))
        checked += 1
    result = {"files_checked":checked, "exact_key_checked":not args.patterns_only,
              "findings":findings, "passed":not findings,
              "git_index_file_set":args.staged,
              "excluded_regenerable_directories":[] if args.staged else sorted(EXCLUDED | ROOT_EXCLUDED)}
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False))
    del secret, needles
    raise SystemExit(1 if findings else 0)


if __name__ == "__main__":
    main()
