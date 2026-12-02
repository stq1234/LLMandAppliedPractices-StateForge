import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from release_manifest.builder import build_manifest
from release_manifest.writer import write_manifest

WORKSPACE = Path(__file__).resolve().parent.parent


class ReleaseManifestTests(unittest.TestCase):
    def test_ready_artifacts_preserve_release_order(self):
        release = [{"release_id": "r1", "version": "1.0", "artifact_ids": ["a", "b"]}]
        artifacts = [
            {"artifact_id": "a", "path": "a.tar", "size_bytes": 12, "publisher": "p", "region": "west", "status": "ready"},
            {"artifact_id": "b", "path": "b.tar", "size_bytes": 20, "publisher": "q", "region": "east", "status": "hold"},
        ]
        result = build_manifest(release, artifacts, "r1")
        self.assertEqual([row["artifact_id"] for row in result["artifacts"]], ["a"])
        self.assertEqual(result["total_bytes"], 12)

    def test_unknown_release_fails(self):
        with self.assertRaises(ValueError):
            build_manifest([], [], "missing")

    def test_unknown_artifact_fails(self):
        release = [{"release_id": "r1", "version": "1.0", "artifact_ids": ["missing"]}]
        with self.assertRaises(ValueError):
            build_manifest(release, [], "r1")

    def test_all_artifacts_share_the_manifest_shape(self):
        release = [{"release_id": "r1", "version": "1.0", "artifact_ids": ["b", "a"]}]
        artifacts = [
            {"artifact_id": "a", "path": "a.tar", "size_bytes": 5, "publisher": "p", "region": "w", "status": "ready"},
            {"artifact_id": "b", "path": "b.tar", "size_bytes": 7, "publisher": "q", "region": "e", "status": "ready"},
        ]
        result = build_manifest(release, artifacts, "r1")
        self.assertEqual(list(result), ["release_id", "version", "artifacts", "total_bytes"])
        self.assertEqual([row["artifact_id"] for row in result["artifacts"]], ["b", "a"])
        self.assertEqual(
            list(result["artifacts"][0]), ["artifact_id", "path", "size_bytes", "publisher", "region"]
        )
        self.assertEqual(result["total_bytes"], 12)

    def test_writer_creates_output_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested" / "build"
            path = write_manifest(output, {"release_id": "r1", "version": "1", "artifacts": [], "total_bytes": 0})
            self.assertTrue(path.is_file())
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["release_id"], "r1")


class CommandLineTests(unittest.TestCase):
    def _run(self, *args):
        return subprocess.run(
            [sys.executable, "-m", "release_manifest", *args],
            cwd=WORKSPACE,
            capture_output=True,
            text=True,
        )

    def test_writes_manifest_and_creates_output_dir(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested" / "build"
            result = self._run(
                "--releases", "data/releases.json",
                "--artifacts", "data/artifacts.json",
                "--release-id", "rel-4.7",
                "--output-dir", str(output),
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            manifest = json.loads((output / "release_manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["version"], "4.7.0")
            self.assertEqual(
                [row["artifact_id"] for row in manifest["artifacts"]],
                ["api-image", "web-bundle", "migration-pack"],
            )
            self.assertEqual(manifest["total_bytes"], 197)

    def test_unknown_release_exits_nonzero_without_output(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "build"
            result = self._run(
                "--releases", "data/releases.json",
                "--artifacts", "data/artifacts.json",
                "--release-id", "rel-9.9",
                "--output-dir", str(output),
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("unknown release", result.stderr)
            self.assertFalse((output / "release_manifest.json").exists())


if __name__ == "__main__":
    unittest.main()
