import json
import tempfile
import unittest
from pathlib import Path

from release_manifest.builder import build_manifest, summarize_by_publisher, summarize_by_region
from release_manifest.cli import main
from release_manifest.writer import write_manifest

ARTIFACTS = [
    {"artifact_id": "a", "path": "a.tar", "size_bytes": 10, "publisher": "p", "region": "west", "status": "blocked"},
    {"artifact_id": "b", "path": "b.tar", "size_bytes": 5, "publisher": "q", "region": "west", "status": "ready"},
    {"artifact_id": "c", "path": "c.tar", "size_bytes": 7, "publisher": "p", "region": "east", "status": "staged"},
    {"artifact_id": "d", "path": "d.tar", "size_bytes": 3, "publisher": "p", "region": "west", "status": "ready"},
]


def _release(bindings):
    return [{"release_id": "r1", "version": "1.0", "bindings": bindings}]


class ReleaseManifestTests(unittest.TestCase):
    def test_enabled_bindings_include_any_status_and_sort_by_priority(self):
        release = _release([
            {"artifact_id": "a", "enabled": True, "priority": 20},
            {"artifact_id": "b", "enabled": True, "priority": 10},
            {"artifact_id": "c", "enabled": False, "priority": 1},
            {"artifact_id": "d", "enabled": True, "priority": 10},
        ])
        rows = build_manifest(release, ARTIFACTS, "r1")
        self.assertEqual([row["artifact_id"] for row in rows], ["b", "d", "a"])

    def test_row_fields_include_release_metadata_and_priority(self):
        release = _release([{"artifact_id": "a", "enabled": True, "priority": 3}])
        rows = build_manifest(release, ARTIFACTS, "r1")
        self.assertEqual(
            rows,
            [{
                "release_id": "r1",
                "version": "1.0",
                "artifact_id": "a",
                "path": "a.tar",
                "size_bytes": 10,
                "publisher": "p",
                "region": "west",
                "priority": 3,
            }],
        )

    def test_unknown_release_fails(self):
        with self.assertRaises(ValueError):
            build_manifest([], [], "missing")

    def test_unknown_referenced_artifact_fails(self):
        release = _release([{"artifact_id": "ghost", "enabled": True, "priority": 1}])
        with self.assertRaises(ValueError):
            build_manifest(release, ARTIFACTS, "r1")

    def test_summaries_match_final_rows(self):
        release = _release([
            {"artifact_id": "a", "enabled": True, "priority": 2},
            {"artifact_id": "b", "enabled": True, "priority": 1},
        ])
        rows = build_manifest(release, ARTIFACTS, "r1")
        self.assertEqual(
            summarize_by_publisher(rows),
            {"p": {"artifact_count": 1, "total_bytes": 10},
             "q": {"artifact_count": 1, "total_bytes": 5}},
        )
        self.assertEqual(
            summarize_by_region(rows),
            {"west": {"artifact_count": 2, "total_bytes": 15, "artifact_ids": ["b", "a"]}},
        )

    def test_cli_writes_jsonl_summaries_and_removes_stale_json(self):
        release = _release([
            {"artifact_id": "a", "enabled": True, "priority": 20},
            {"artifact_id": "b", "enabled": True, "priority": 10},
            {"artifact_id": "c", "enabled": False, "priority": 1},
        ])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "releases.json").write_text(json.dumps({"releases": release}), encoding="utf-8")
            (root / "artifacts.json").write_text(json.dumps({"artifacts": ARTIFACTS}), encoding="utf-8")
            output = root / "nested" / "build"
            output.mkdir(parents=True)
            stale = output / "release_manifest.json"
            stale.write_text("{}", encoding="utf-8")
            code = main([
                "--releases", str(root / "releases.json"),
                "--artifacts", str(root / "artifacts.json"),
                "--release-id", "r1",
                "--output-dir", str(output),
            ])
            self.assertEqual(code, 0)
            self.assertFalse(stale.exists())
            lines = (output / "release_manifest.jsonl").read_text(encoding="utf-8").splitlines()
            rows = [json.loads(line) for line in lines]
            self.assertEqual([row["artifact_id"] for row in rows], ["b", "a"])
            self.assertEqual(
                set(rows[0]),
                {"release_id", "version", "artifact_id", "path", "size_bytes", "publisher", "region", "priority"},
            )
            publisher_totals = json.loads((output / "publisher_totals.json").read_text(encoding="utf-8"))
            rollout_plan = json.loads((output / "rollout_plan.json").read_text(encoding="utf-8"))
            self.assertEqual(publisher_totals, {"p": {"artifact_count": 1, "total_bytes": 10},
                                                "q": {"artifact_count": 1, "total_bytes": 5}})
            self.assertEqual(rollout_plan, {"west": {"artifact_count": 2, "total_bytes": 15,
                                                     "artifact_ids": ["b", "a"]}})
            rollout_ids = [i for region in rollout_plan.values() for i in region["artifact_ids"]]
            self.assertEqual(rollout_ids, [row["artifact_id"] for row in rows])
            self.assertEqual(sum(v["artifact_count"] for v in publisher_totals.values()), len(rows))
            self.assertEqual(sum(v["total_bytes"] for v in publisher_totals.values()),
                             sum(row["size_bytes"] for row in rows))

    def test_writer_creates_output_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested" / "build"
            path = write_manifest(output, [{"release_id": "r1", "artifact_id": "a", "priority": 1}])
            self.assertTrue(path.is_file())
            self.assertEqual(path.name, "release_manifest.jsonl")
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["release_id"], "r1")


if __name__ == "__main__":
    unittest.main()
