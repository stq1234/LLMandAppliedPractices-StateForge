import json
import tempfile
import unittest
from pathlib import Path

from release_manifest.builder import build_manifest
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

    def test_writer_creates_output_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested" / "build"
            path = write_manifest(output, {"release_id": "r1", "version": "1", "artifacts": [], "total_bytes": 0})
            self.assertTrue(path.is_file())
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["release_id"], "r1")
            self.assertTrue((output / "publisher_totals.json").is_file())
            self.assertTrue((output / "rollout_plan.json").is_file())

    def test_publisher_totals_group_by_publisher(self):
        rows = [
            {"artifact_id": "a", "publisher": "p", "size_bytes": 12},
            {"artifact_id": "b", "publisher": "q", "size_bytes": 20},
            {"artifact_id": "c", "publisher": "p", "size_bytes": 8},
        ]
        self.assertEqual(
            publisher_totals(rows),
            {
                "p": {"artifact_count": 2, "total_bytes": 20},
                "q": {"artifact_count": 1, "total_bytes": 20},
            },
        )

    def test_rollout_plan_groups_by_region_in_manifest_order(self):
        rows = [
            {"artifact_id": "a", "region": "west", "size_bytes": 12},
            {"artifact_id": "b", "region": "east", "size_bytes": 20},
            {"artifact_id": "c", "region": "west", "size_bytes": 8},
        ]
        self.assertEqual(
            rollout_plan(rows),
            {
                "west": {"artifact_count": 2, "total_bytes": 20, "artifact_ids": ["a", "c"]},
                "east": {"artifact_count": 1, "total_bytes": 20, "artifact_ids": ["b"]},
            },
        )

    def test_summaries_match_manifest_rows(self):
        release = [{"release_id": "r1", "version": "1.0", "artifact_ids": ["a", "b", "c"]}]
        artifacts = [
            {"artifact_id": "a", "path": "a.tar", "size_bytes": 12, "publisher": "p", "region": "west", "status": "ready"},
            {"artifact_id": "b", "path": "b.tar", "size_bytes": 20, "publisher": "q", "region": "east", "status": "hold"},
            {"artifact_id": "c", "path": "c.tar", "size_bytes": 8, "publisher": "p", "region": "west", "status": "ready"},
        ]
        manifest = build_manifest(release, artifacts, "r1")
        self.assertEqual([row["artifact_id"] for row in manifest["artifacts"]], ["a", "c"])
        self.assertEqual(publisher_totals(manifest["artifacts"]), {"p": {"artifact_count": 2, "total_bytes": 20}})
        self.assertEqual(
            rollout_plan(manifest["artifacts"]),
            {"west": {"artifact_count": 2, "total_bytes": 20, "artifact_ids": ["a", "c"]}},
        )


if __name__ == "__main__":
    unittest.main()
