import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from release_manifest.builder import build_manifest
from release_manifest.cli import main
from release_manifest.reports import publisher_totals, rollout_plan
from release_manifest.writer import write_manifest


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
        release = [{"release_id": "r1", "version": "1.0", "artifact_ids": ["a", "missing"]}]
        artifacts = [
            {"artifact_id": "a", "path": "a.tar", "size_bytes": 1, "publisher": "p", "region": "west", "status": "ready"},
        ]
        with self.assertRaises(ValueError):
            build_manifest(release, artifacts, "r1")

    def test_publisher_totals_aggregate_ready_rows(self):
        rows = [
            {"artifact_id": "a", "size_bytes": 5, "publisher": "p", "region": "west"},
            {"artifact_id": "b", "size_bytes": 7, "publisher": "q", "region": "east"},
            {"artifact_id": "c", "size_bytes": 3, "publisher": "p", "region": "west"},
        ]
        self.assertEqual(publisher_totals(rows), {
            "p": {"artifact_count": 2, "total_bytes": 8},
            "q": {"artifact_count": 1, "total_bytes": 7},
        })

    def test_rollout_plan_keeps_manifest_order(self):
        rows = [
            {"artifact_id": "a", "size_bytes": 5, "publisher": "p", "region": "west"},
            {"artifact_id": "b", "size_bytes": 7, "publisher": "q", "region": "east"},
            {"artifact_id": "c", "size_bytes": 3, "publisher": "p", "region": "west"},
        ]
        self.assertEqual(rollout_plan(rows), {
            "west": {"artifact_count": 2, "total_bytes": 8, "artifact_ids": ["a", "c"]},
            "east": {"artifact_count": 1, "total_bytes": 7, "artifact_ids": ["b"]},
        })

    def test_writer_creates_output_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested" / "build"
            path = write_manifest(output, {"release_id": "r1", "version": "1", "artifacts": [], "total_bytes": 0})
            self.assertTrue(path.is_file())
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["release_id"], "r1")


class CliTests(unittest.TestCase):
    def _write_inputs(self, directory, release_id="rel-1"):
        releases = Path(directory) / "releases.json"
        artifacts = Path(directory) / "artifacts.json"
        releases.write_text(json.dumps({"releases": [
            {"release_id": "rel-1", "version": "1.2.3", "artifact_ids": ["a", "b", "c"]},
        ]}), encoding="utf-8")
        artifacts.write_text(json.dumps({"artifacts": [
            {"artifact_id": "a", "path": "a.tar", "size_bytes": 5, "publisher": "p", "region": "west", "status": "ready"},
            {"artifact_id": "b", "path": "b.tar", "size_bytes": 7, "publisher": "q", "region": "east", "status": "hold"},
            {"artifact_id": "c", "path": "c.tar", "size_bytes": 3, "publisher": "r", "region": "north", "status": "ready"},
        ]}), encoding="utf-8")
        return releases, artifacts

    def test_cli_writes_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            releases, artifacts = self._write_inputs(directory)
            output = Path(directory) / "nested" / "build"
            status = main([
                "--releases", str(releases),
                "--artifacts", str(artifacts),
                "--release-id", "rel-1",
                "--output-dir", str(output),
            ])
            self.assertEqual(status, 0)
            manifest = json.loads((output / "release_manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["release_id"], "rel-1")
            self.assertEqual(manifest["version"], "1.2.3")
            self.assertEqual([row["artifact_id"] for row in manifest["artifacts"]], ["a", "c"])
            self.assertEqual([row["size_bytes"] for row in manifest["artifacts"]], [5, 3])
            self.assertEqual(manifest["total_bytes"], 8)

            publishers = json.loads((output / "publisher_totals.json").read_text(encoding="utf-8"))
            self.assertEqual(publishers, {
                "p": {"artifact_count": 1, "total_bytes": 5},
                "r": {"artifact_count": 1, "total_bytes": 3},
            })

            rollout = json.loads((output / "rollout_plan.json").read_text(encoding="utf-8"))
            self.assertEqual(rollout, {
                "west": {"artifact_count": 1, "total_bytes": 5, "artifact_ids": ["a"]},
                "north": {"artifact_count": 1, "total_bytes": 3, "artifact_ids": ["c"]},
            })

            # Summaries must describe exactly the manifest's ready rows.
            rows = manifest["artifacts"]
            self.assertEqual(sum(v["artifact_count"] for v in publishers.values()), len(rows))
            self.assertEqual(sum(v["total_bytes"] for v in publishers.values()), manifest["total_bytes"])
            self.assertEqual(sum(v["artifact_count"] for v in rollout.values()), len(rows))
            self.assertEqual(sum(v["total_bytes"] for v in rollout.values()), manifest["total_bytes"])
            planned = [aid for entry in rollout.values() for aid in entry["artifact_ids"]]
            self.assertEqual(sorted(planned), sorted(row["artifact_id"] for row in rows))

    def test_cli_unknown_release_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as directory:
            releases, artifacts = self._write_inputs(directory)
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit) as raised:
                main([
                    "--releases", str(releases),
                    "--artifacts", str(artifacts),
                    "--release-id", "nope",
                    "--output-dir", str(Path(directory) / "build"),
                ])
            self.assertNotEqual(raised.exception.code, 0)

    def test_cli_unknown_artifact_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as directory:
            releases, artifacts = self._write_inputs(directory)
            releases.write_text(json.dumps({"releases": [
                {"release_id": "rel-1", "version": "1.2.3", "artifact_ids": ["a", "ghost"]},
            ]}), encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as raised:
                main([
                    "--releases", str(releases),
                    "--artifacts", str(artifacts),
                    "--release-id", "rel-1",
                    "--output-dir", str(Path(directory) / "build"),
                ])
            self.assertNotEqual(raised.exception.code, 0)


if __name__ == "__main__":
    unittest.main()
