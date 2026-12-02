import json
import tempfile
import unittest
from pathlib import Path

from release_manifest.builder import build_manifest, summarize_by_publisher, summarize_by_region
from release_manifest.cli import main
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

    def test_summaries_match_manifest_rows(self):
        release = [{"release_id": "r1", "version": "1.0", "artifact_ids": ["a", "b", "c", "d"]}]
        artifacts = [
            {"artifact_id": "a", "path": "a", "size_bytes": 10, "publisher": "p", "region": "west", "status": "ready"},
            {"artifact_id": "b", "path": "b", "size_bytes": 5, "publisher": "q", "region": "west", "status": "hold"},
            {"artifact_id": "c", "path": "c", "size_bytes": 7, "publisher": "p", "region": "east", "status": "ready"},
            {"artifact_id": "d", "path": "d", "size_bytes": 3, "publisher": "p", "region": "west", "status": "ready"},
        ]
        manifest = build_manifest(release, artifacts, "r1")
        rows = manifest["artifacts"]
        self.assertEqual([row["artifact_id"] for row in rows], ["a", "c", "d"])
        self.assertEqual(
            summarize_by_publisher(rows),
            {"p": {"artifact_count": 3, "total_bytes": 20}},
        )
        self.assertEqual(
            summarize_by_region(rows),
            {
                "west": {"artifact_count": 2, "total_bytes": 13, "artifact_ids": ["a", "d"]},
                "east": {"artifact_count": 1, "total_bytes": 7, "artifact_ids": ["c"]},
            },
        )

    def test_cli_writes_all_three_documents_consistently(self):
        releases = {"releases": [{"release_id": "r1", "version": "1.0", "artifact_ids": ["a", "b", "c"]}]}
        artifacts = {"artifacts": [
            {"artifact_id": "a", "path": "a", "size_bytes": 10, "publisher": "p", "region": "west", "status": "ready"},
            {"artifact_id": "b", "path": "b", "size_bytes": 4, "publisher": "p", "region": "east", "status": "ready"},
            {"artifact_id": "c", "path": "c", "size_bytes": 1, "publisher": "p", "region": "west", "status": "blocked"},
        ]}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "releases.json").write_text(json.dumps(releases), encoding="utf-8")
            (root / "artifacts.json").write_text(json.dumps(artifacts), encoding="utf-8")
            output = root / "nested" / "build"
            code = main([
                "--releases", str(root / "releases.json"),
                "--artifacts", str(root / "artifacts.json"),
                "--release-id", "r1",
                "--output-dir", str(output),
            ])
            self.assertEqual(code, 0)
            manifest = json.loads((output / "release_manifest.json").read_text(encoding="utf-8"))
            publisher_totals = json.loads((output / "publisher_totals.json").read_text(encoding="utf-8"))
            rollout_plan = json.loads((output / "rollout_plan.json").read_text(encoding="utf-8"))
            rows = manifest["artifacts"]
            self.assertEqual([row["artifact_id"] for row in rows], ["a", "b"])
            self.assertEqual(manifest["total_bytes"], 14)
            self.assertEqual(publisher_totals, {"p": {"artifact_count": 2, "total_bytes": 14}})
            self.assertEqual(
                rollout_plan,
                {
                    "west": {"artifact_count": 1, "total_bytes": 10, "artifact_ids": ["a"]},
                    "east": {"artifact_count": 1, "total_bytes": 4, "artifact_ids": ["b"]},
                },
            )
            manifest_ids = [row["artifact_id"] for row in rows]
            rollout_ids = [i for region in rollout_plan.values() for i in region["artifact_ids"]]
            self.assertEqual(sorted(rollout_ids), sorted(manifest_ids))
            self.assertEqual(sum(v["artifact_count"] for v in publisher_totals.values()), len(rows))
            self.assertEqual(sum(v["total_bytes"] for v in publisher_totals.values()), manifest["total_bytes"])


if __name__ == "__main__":
    unittest.main()
