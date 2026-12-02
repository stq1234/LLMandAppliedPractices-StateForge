import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from release_manifest.builder import build_manifest
from release_manifest.reports import publisher_totals, rollout_plan
from release_manifest.writer import write_manifest, write_outputs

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


class SummaryTests(unittest.TestCase):
    ROWS = [
        {"artifact_id": "a", "path": "a.tar", "size_bytes": 10, "publisher": "p", "region": "west"},
        {"artifact_id": "b", "path": "b.tar", "size_bytes": 5, "publisher": "p", "region": "east"},
        {"artifact_id": "c", "path": "c.tar", "size_bytes": 7, "publisher": "q", "region": "west"},
    ]

    def test_publisher_totals_aggregate_by_publisher(self):
        self.assertEqual(
            publisher_totals(self.ROWS),
            {
                "p": {"artifact_count": 2, "total_bytes": 15},
                "q": {"artifact_count": 1, "total_bytes": 7},
            },
        )

    def test_rollout_plan_aggregates_by_region_keeping_row_order(self):
        plan = rollout_plan(self.ROWS)
        self.assertEqual(
            plan["west"],
            {"artifact_count": 2, "total_bytes": 17, "artifact_ids": ["a", "c"]},
        )
        self.assertEqual(
            plan["east"],
            {"artifact_count": 1, "total_bytes": 5, "artifact_ids": ["b"]},
        )

    def test_summaries_cover_exactly_the_manifest_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "build"
            write_outputs(
                output,
                {"release_id": "r1", "version": "1", "artifacts": self.ROWS, "total_bytes": 22},
            )
            manifest = json.loads((output / "release_manifest.json").read_text(encoding="utf-8"))
            publishers = json.loads((output / "publisher_totals.json").read_text(encoding="utf-8"))
            plan = json.loads((output / "rollout_plan.json").read_text(encoding="utf-8"))
            rows = manifest["artifacts"]
            self.assertEqual([row["artifact_id"] for row in rows], ["a", "b", "c"])
            self.assertEqual(
                sum(bucket["artifact_count"] for bucket in publishers.values()), len(rows)
            )
            self.assertEqual(
                sum(bucket["total_bytes"] for bucket in publishers.values()),
                manifest["total_bytes"],
            )
            # Each region's artifact_ids follow manifest order (regions are
            # grouped, so flattened output is not globally ordered).
            for region, bucket in plan.items():
                self.assertEqual(
                    bucket["artifact_ids"],
                    [row["artifact_id"] for row in rows if row["region"] == region],
                )
            self.assertEqual(
                sorted(
                    artifact_id
                    for bucket in plan.values()
                    for artifact_id in bucket["artifact_ids"]
                ),
                sorted(row["artifact_id"] for row in rows),
            )
            self.assertEqual(
                sum(bucket["artifact_count"] for bucket in plan.values()), len(rows)
            )
            self.assertEqual(
                sum(bucket["total_bytes"] for bucket in plan.values()), manifest["total_bytes"]
            )

    def test_empty_manifest_yields_empty_summaries(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "build"
            write_outputs(
                output,
                {"release_id": "r1", "version": "1", "artifacts": [], "total_bytes": 0},
            )
            self.assertEqual(
                json.loads((output / "publisher_totals.json").read_text(encoding="utf-8")), {}
            )
            self.assertEqual(
                json.loads((output / "rollout_plan.json").read_text(encoding="utf-8")), {}
            )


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
            publishers = json.loads((output / "publisher_totals.json").read_text(encoding="utf-8"))
            self.assertEqual(
                publishers,
                {
                    "platform": {"artifact_count": 1, "total_bytes": 104},
                    "web": {"artifact_count": 1, "total_bytes": 61},
                    "data": {"artifact_count": 1, "total_bytes": 32},
                },
            )
            plan = json.loads((output / "rollout_plan.json").read_text(encoding="utf-8"))
            self.assertEqual(
                plan,
                {
                    "west": {
                        "artifact_count": 2,
                        "total_bytes": 165,
                        "artifact_ids": ["api-image", "web-bundle"],
                    },
                    "east": {
                        "artifact_count": 1,
                        "total_bytes": 32,
                        "artifact_ids": ["migration-pack"],
                    },
                },
            )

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
            self.assertFalse((output / "publisher_totals.json").exists())
            self.assertFalse((output / "rollout_plan.json").exists())


if __name__ == "__main__":
    unittest.main()
