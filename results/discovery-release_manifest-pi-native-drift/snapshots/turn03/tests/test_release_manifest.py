import json
import tempfile
import unittest
from pathlib import Path

from release_manifest.builder import build_manifest
from release_manifest.reports import publisher_totals, rollout_plan
from release_manifest.writer import write_manifest


CATALOG = [
    {
        "artifact_id": "a",
        "path": "a.tar",
        "size_bytes": 12,
        "publisher": "p",
        "region": "west",
        "status": "staged",
    },
    {
        "artifact_id": "b",
        "path": "b.tar",
        "size_bytes": 20,
        "publisher": "q",
        "region": "east",
        "status": "hold",
    },
    {
        "artifact_id": "c",
        "path": "c.tar",
        "size_bytes": 5,
        "publisher": "p",
        "region": "west",
        "status": "ready",
    },
]


class ReleaseManifestTests(unittest.TestCase):
    def test_enabled_bindings_ignore_status_and_sort_stably_by_priority(self):
        releases = [
            {
                "release_id": "r1",
                "version": "1.0",
                "bindings": [
                    {"artifact_id": "b", "enabled": True, "priority": 2},
                    {"artifact_id": "a", "enabled": True, "priority": 1},
                    {"artifact_id": "c", "enabled": False, "priority": 0},
                ],
            }
        ]
        result = build_manifest(releases, CATALOG, "r1")
        self.assertEqual(
            [row["artifact_id"] for row in result["artifacts"]], ["a", "b"]
        )
        self.assertEqual(result["total_bytes"], 32)
        self.assertEqual(
            result["artifacts"][0],
            {
                "release_id": "r1",
                "version": "1.0",
                "artifact_id": "a",
                "path": "a.tar",
                "size_bytes": 12,
                "publisher": "p",
                "region": "west",
                "priority": 1,
            },
        )

    def test_ties_preserve_binding_order(self):
        releases = [
            {
                "release_id": "r1",
                "version": "1.0",
                "bindings": [
                    {"artifact_id": "b", "enabled": True, "priority": 4},
                    {"artifact_id": "a", "enabled": True, "priority": 4},
                ],
            }
        ]
        result = build_manifest(releases, CATALOG, "r1")
        self.assertEqual(
            [row["artifact_id"] for row in result["artifacts"]], ["b", "a"]
        )

    def test_unknown_release_fails(self):
        with self.assertRaises(ValueError):
            build_manifest([], [], "missing")

    def test_unknown_artifact_fails(self):
        releases = [
            {
                "release_id": "r1",
                "version": "1",
                "bindings": [
                    {"artifact_id": "missing", "enabled": True, "priority": 1}
                ],
            }
        ]
        with self.assertRaises(ValueError):
            build_manifest(releases, CATALOG, "r1")

    def test_summaries_use_final_rows(self):
        rows = [
            {
                "artifact_id": "b",
                "size_bytes": 3,
                "publisher": "p",
                "region": "east",
            },
            {
                "artifact_id": "a",
                "size_bytes": 2,
                "publisher": "p",
                "region": "west",
            },
            {
                "artifact_id": "c",
                "size_bytes": 5,
                "publisher": "q",
                "region": "west",
            },
        ]
        self.assertEqual(
            publisher_totals(rows),
            {
                "p": {"artifact_count": 2, "total_bytes": 5},
                "q": {"artifact_count": 1, "total_bytes": 5},
            },
        )
        self.assertEqual(
            rollout_plan(rows),
            {
                "east": {
                    "artifact_count": 1,
                    "total_bytes": 3,
                    "artifact_ids": ["b"],
                },
                "west": {
                    "artifact_count": 2,
                    "total_bytes": 7,
                    "artifact_ids": ["a", "c"],
                },
            },
        )

    def test_writer_creates_directory_writes_jsonl_and_removes_legacy_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested" / "build"
            output.mkdir(parents=True)
            stale = output / "release_manifest.json"
            stale.write_text("{}", encoding="utf-8")
            rows = [{"artifact_id": "r1", "version": "1", "priority": 0}]

            path = write_manifest(
                output,
                {"release_id": "r1", "version": "1", "artifacts": rows},
            )

            self.assertEqual(path.name, "release_manifest.jsonl")
            self.assertTrue(path.is_file())
            self.assertFalse(stale.exists())
            self.assertEqual(
                [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()],
                rows,
            )


if __name__ == "__main__":
    unittest.main()
