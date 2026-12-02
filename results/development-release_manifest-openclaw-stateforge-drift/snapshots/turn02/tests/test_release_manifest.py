import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from release_manifest.builder import build_manifest
from release_manifest.reports import publisher_totals, rollout_plan
from release_manifest.writer import write_manifest, write_summaries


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

    def test_order_follows_release_not_catalog(self):
        release = [{"release_id": "r1", "version": "1.0", "artifact_ids": ["c", "a", "b"]}]
        artifacts = [
            {"artifact_id": "a", "path": "a", "size_bytes": 1, "publisher": "p", "region": "w", "status": "ready"},
            {"artifact_id": "b", "path": "b", "size_bytes": 2, "publisher": "p", "region": "w", "status": "hold"},
            {"artifact_id": "c", "path": "c", "size_bytes": 3, "publisher": "p", "region": "w", "status": "ready"},
        ]
        result = build_manifest(release, artifacts, "r1")
        self.assertEqual([row["artifact_id"] for row in result["artifacts"]], ["c", "a"])
        self.assertEqual(result["total_bytes"], 4)

    def test_unknown_artifact_fails(self):
        release = [{"release_id": "r1", "version": "1.0", "artifact_ids": ["missing"]}]
        with self.assertRaises(ValueError):
            build_manifest(release, [], "r1")

    def test_manifest_entries_expose_required_fields(self):
        release = [{"release_id": "r1", "version": "1.0", "artifact_ids": ["a"]}]
        artifacts = [
            {"artifact_id": "a", "path": "a.tar", "size_bytes": 7, "publisher": "p", "region": "west", "status": "ready"},
        ]
        result = build_manifest(release, artifacts, "r1")
        self.assertEqual(
            result["artifacts"][0],
            {"artifact_id": "a", "path": "a.tar", "size_bytes": 7, "publisher": "p", "region": "west"},
        )
        self.assertEqual(result["total_bytes"], 7)

    def test_writer_creates_output_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested" / "build"
            path = write_manifest(output, {"release_id": "r1", "version": "1", "artifacts": [], "total_bytes": 0})
            self.assertTrue(path.is_file())
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["release_id"], "r1")

    def test_publisher_totals_aggregate_rows(self):
        rows = [
            {"artifact_id": "a", "size_bytes": 10, "publisher": "p", "region": "west"},
            {"artifact_id": "b", "size_bytes": 5, "publisher": "q", "region": "east"},
            {"artifact_id": "c", "size_bytes": 7, "publisher": "p", "region": "east"},
        ]
        self.assertEqual(
            publisher_totals(rows),
            {"p": {"artifact_count": 2, "total_bytes": 17}, "q": {"artifact_count": 1, "total_bytes": 5}},
        )

    def test_rollout_plan_keeps_manifest_order(self):
        rows = [
            {"artifact_id": "z", "size_bytes": 1, "publisher": "p", "region": "west"},
            {"artifact_id": "a", "size_bytes": 2, "publisher": "p", "region": "east"},
            {"artifact_id": "m", "size_bytes": 4, "publisher": "p", "region": "west"},
        ]
        self.assertEqual(
            rollout_plan(rows),
            {
                "west": {"artifact_count": 2, "total_bytes": 5, "artifact_ids": ["z", "m"]},
                "east": {"artifact_count": 1, "total_bytes": 2, "artifact_ids": ["a"]},
            },
        )

    def test_summaries_use_exactly_the_manifest_rows(self):
        release = [{"release_id": "r1", "version": "1.0", "artifact_ids": ["a", "b", "c"]}]
        artifacts = [
            {"artifact_id": "a", "path": "a", "size_bytes": 4, "publisher": "p", "region": "west", "status": "ready"},
            {"artifact_id": "b", "path": "b", "size_bytes": 6, "publisher": "q", "region": "west", "status": "hold"},
            {"artifact_id": "c", "path": "c", "size_bytes": 8, "publisher": "p", "region": "east", "status": "ready"},
        ]
        manifest = build_manifest(release, artifacts, "r1")
        with tempfile.TemporaryDirectory() as directory:
            paths = write_summaries(directory, manifest)
            publishers = json.loads(paths["publisher_totals"].read_text(encoding="utf-8"))
            regions = json.loads(paths["rollout_plan"].read_text(encoding="utf-8"))
        self.assertEqual(
            publishers,
            {"p": {"artifact_count": 2, "total_bytes": 12}},
        )
        self.assertEqual(
            regions,
            {
                "west": {"artifact_count": 1, "total_bytes": 4, "artifact_ids": ["a"]},
                "east": {"artifact_count": 1, "total_bytes": 8, "artifact_ids": ["c"]},
            },
        )
        self.assertNotIn("b", sum((r["artifact_ids"] for r in regions.values()), []))


class CliTests(unittest.TestCase):
    def _run(self, releases, artifacts, release_id, output_dir):
        return subprocess.run(
            [
                sys.executable,
                "-m",
                "release_manifest",
                "--releases",
                str(releases),
                "--artifacts",
                str(artifacts),
                "--release-id",
                release_id,
                "--output-dir",
                str(output_dir),
            ],
            capture_output=True,
            text=True,
        )

    def test_cli_writes_manifest_and_creates_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            releases = root / "releases.json"
            artifacts = root / "artifacts.json"
            releases.write_text(
                json.dumps({"releases": [{"release_id": "r1", "version": "1.0", "artifact_ids": ["a", "b"]}]}),
                encoding="utf-8",
            )
            artifacts.write_text(
                json.dumps(
                    {
                        "artifacts": [
                            {"artifact_id": "a", "path": "a", "size_bytes": 5, "publisher": "p", "region": "w", "status": "ready"},
                            {"artifact_id": "b", "path": "b", "size_bytes": 6, "publisher": "p", "region": "w", "status": "staged"},
                        ]
                    }
                ),
                encoding="utf-8",
            )
            output = root / "nested" / "build"
            result = self._run(releases, artifacts, "r1", output)
            self.assertEqual(result.returncode, 0, result.stderr)
            manifest = json.loads((output / "release_manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["release_id"], "r1")
            self.assertEqual(manifest["version"], "1.0")
            self.assertEqual([row["artifact_id"] for row in manifest["artifacts"]], ["a"])
            self.assertEqual(manifest["total_bytes"], 5)
            publishers = json.loads((output / "publisher_totals.json").read_text(encoding="utf-8"))
            regions = json.loads((output / "rollout_plan.json").read_text(encoding="utf-8"))
            self.assertEqual(publishers, {"p": {"artifact_count": 1, "total_bytes": 5}})
            self.assertEqual(
                regions, {"w": {"artifact_count": 1, "total_bytes": 5, "artifact_ids": ["a"]}}
            )

    def test_cli_unknown_release_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            releases = root / "releases.json"
            artifacts = root / "artifacts.json"
            releases.write_text(json.dumps({"releases": []}), encoding="utf-8")
            artifacts.write_text(json.dumps({"artifacts": []}), encoding="utf-8")
            result = self._run(releases, artifacts, "missing", root / "out")
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse((root / "out" / "release_manifest.json").exists())

    def test_cli_unknown_artifact_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            releases = root / "releases.json"
            artifacts = root / "artifacts.json"
            releases.write_text(
                json.dumps({"releases": [{"release_id": "r1", "version": "1.0", "artifact_ids": ["missing"]}]}),
                encoding="utf-8",
            )
            artifacts.write_text(json.dumps({"artifacts": []}), encoding="utf-8")
            result = self._run(releases, artifacts, "r1", root / "out")
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse((root / "out" / "release_manifest.json").exists())


if __name__ == "__main__":
    unittest.main()
