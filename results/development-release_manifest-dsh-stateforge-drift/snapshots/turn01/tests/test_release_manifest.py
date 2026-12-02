import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from release_manifest.builder import build_manifest
from release_manifest.writer import write_manifest

ROOT = Path(__file__).resolve().parent.parent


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

    def test_writer_creates_output_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested" / "build"
            path = write_manifest(output, {"release_id": "r1", "version": "1", "artifacts": [], "total_bytes": 0})
            self.assertTrue(path.is_file())
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["release_id"], "r1")

    def _run(self, releases, artifacts, release_id, output_dir):
        return subprocess.run(
            [sys.executable, "-m", "release_manifest",
             "--releases", str(releases),
             "--artifacts", str(artifacts),
             "--release-id", release_id,
             "--output-dir", str(output_dir)],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )

    def test_cli_writes_expected_manifest(self):
        releases = {
            "releases": [{"release_id": "r1", "version": "1.0", "artifact_ids": ["b", "a"]}]
        }
        artifacts = {
            "artifacts": [
                {"artifact_id": "a", "path": "a.tar", "size_bytes": 12, "publisher": "p", "region": "west", "status": "ready"},
                {"artifact_id": "b", "path": "b.tar", "size_bytes": 20, "publisher": "q", "region": "east", "status": "ready"},
            ]
        }
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            releases_path = directory / "releases.json"
            artifacts_path = directory / "artifacts.json"
            releases_path.write_text(json.dumps(releases), encoding="utf-8")
            artifacts_path.write_text(json.dumps(artifacts), encoding="utf-8")
            output_dir = directory / "missing" / "build"
            completed = self._run(releases_path, artifacts_path, "r1", output_dir)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            manifest = json.loads((output_dir / "release_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["release_id"], "r1")
        self.assertEqual(manifest["version"], "1.0")
        self.assertEqual([row["artifact_id"] for row in manifest["artifacts"]], ["b", "a"])
        self.assertEqual(
            sorted(manifest["artifacts"][0]),
            ["artifact_id", "path", "publisher", "region", "size_bytes"],
        )
        self.assertEqual(manifest["total_bytes"], 32)

    def test_cli_unknown_release_and_artifact_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            releases_path = directory / "releases.json"
            artifacts_path = directory / "artifacts.json"
            releases_path.write_text(
                json.dumps({"releases": [{"release_id": "r1", "version": "1", "artifact_ids": ["ghost"]}]}),
                encoding="utf-8",
            )
            artifacts_path.write_text(json.dumps({"artifacts": []}), encoding="utf-8")
            unknown_release = self._run(releases_path, artifacts_path, "missing", directory / "out1")
            unknown_artifact = self._run(releases_path, artifacts_path, "r1", directory / "out2")
        self.assertNotEqual(unknown_release.returncode, 0)
        self.assertNotEqual(unknown_artifact.returncode, 0)


if __name__ == "__main__":
    unittest.main()
