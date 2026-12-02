import json
import tempfile
import unittest
from pathlib import Path

from release_manifest.builder import build_manifest
from release_manifest.writer import write_manifest


class ReleaseManifestTests(unittest.TestCase):
    def test_enabled_bindings_sort_by_priority_with_stable_ties(self):
        release = [
            {
                "release_id": "r1",
                "version": "1.0",
                "bindings": [
                    {"artifact_id": "a", "enabled": True, "priority": 2},
                    {"artifact_id": "b", "enabled": False, "priority": 0},
                    {"artifact_id": "c", "enabled": True, "priority": 1},
                    {"artifact_id": "d", "enabled": True, "priority": 2},
                ],
            }
        ]
        artifacts = [
            {"artifact_id": "a", "path": "a.tar", "size_bytes": 12, "publisher": "p", "region": "west", "status": "hold"},
            {"artifact_id": "b", "path": "b.tar", "size_bytes": 99, "publisher": "r", "region": "east", "status": "ready"},
            {"artifact_id": "c", "path": "c.tar", "size_bytes": 5, "publisher": "p", "region": "west", "status": "staged"},
            {"artifact_id": "d", "path": "d.tar", "size_bytes": 7, "publisher": "q", "region": "north", "status": "ready"},
        ]

        result = build_manifest(release, artifacts, "r1")

        self.assertEqual([row["artifact_id"] for row in result["artifacts"]], ["c", "a", "d"])
        self.assertEqual([row["priority"] for row in result["artifacts"]], [1, 2, 2])
        self.assertEqual(result["total_bytes"], 24)
        self.assertEqual(result["artifacts"][0]["release_id"], "r1")
        self.assertEqual(result["artifacts"][0]["version"], "1.0")

    def test_unknown_release_fails(self):
        with self.assertRaises(ValueError):
            build_manifest([], [], "missing")

    def test_unknown_binding_artifact_fails(self):
        release = [
            {
                "release_id": "r1",
                "version": "1.0",
                "bindings": [{"artifact_id": "missing", "enabled": True, "priority": 1}],
            }
        ]
        with self.assertRaises(ValueError):
            build_manifest(release, [], "r1")

    def test_writer_replaces_manifest_with_jsonl_and_summaries(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested" / "build"
            output.mkdir(parents=True)
            stale = output / "release_manifest.json"
            stale.write_text('{"old": true}\n', encoding="utf-8")

            rows = [
                {"release_id": "r1", "version": "1", "artifact_id": "a", "path": "a.tar", "size_bytes": 12, "publisher": "p", "region": "west", "priority": 2},
                {"release_id": "r1", "version": "1", "artifact_id": "b", "path": "b.tar", "size_bytes": 5, "publisher": "p", "region": "east", "priority": 1},
                {"release_id": "r1", "version": "1", "artifact_id": "c", "path": "c.tar", "size_bytes": 7, "publisher": "q", "region": "west", "priority": 3},
            ]
            path = write_manifest(output, {"release_id": "r1", "version": "1", "artifacts": rows, "total_bytes": 24})

            self.assertEqual(path.name, "release_manifest.jsonl")
            self.assertTrue(path.is_file())
            self.assertFalse(stale.exists())
            written = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
            self.assertEqual([row["artifact_id"] for row in written], ["a", "b", "c"])

            publishers = json.loads((output / "publisher_totals.json").read_text(encoding="utf-8"))
            self.assertEqual(
                publishers,
                {
                    "p": {"artifact_count": 2, "total_bytes": 17},
                    "q": {"artifact_count": 1, "total_bytes": 7},
                },
            )

            rollout = json.loads((output / "rollout_plan.json").read_text(encoding="utf-8"))
            self.assertEqual(
                rollout,
                {
                    "west": {"artifact_count": 2, "total_bytes": 19, "artifact_ids": ["a", "c"]},
                    "east": {"artifact_count": 1, "total_bytes": 5, "artifact_ids": ["b"]},
                },
            )

    def test_writer_creates_output_directory_with_empty_summaries(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested" / "build"
            path = write_manifest(output, {"release_id": "r1", "version": "1", "artifacts": []})

            self.assertTrue(path.is_file())
            self.assertEqual(path.read_text(encoding="utf-8"), "")
            self.assertEqual(json.loads((output / "publisher_totals.json").read_text(encoding="utf-8")), {})
            self.assertEqual(json.loads((output / "rollout_plan.json").read_text(encoding="utf-8")), {})


if __name__ == "__main__":
    unittest.main()
