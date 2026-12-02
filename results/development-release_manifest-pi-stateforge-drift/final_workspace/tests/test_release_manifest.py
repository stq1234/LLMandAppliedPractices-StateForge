import json
import tempfile
import unittest
from pathlib import Path

from release_manifest.builder import build_manifest, build_rows
from release_manifest.reports import publisher_totals, rollout_plan
from release_manifest.writer import write_manifest


def artifact(artifact_id, size, publisher="p", region="west", status="ready"):
    return {
        "artifact_id": artifact_id,
        "path": artifact_id + ".tar",
        "size_bytes": size,
        "publisher": publisher,
        "region": region,
        "status": status,
    }


def binding(artifact_id, enabled=True, priority=0):
    return {"artifact_id": artifact_id, "enabled": enabled, "priority": priority}


def load_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


class ReleaseManifestTests(unittest.TestCase):
    def test_enabled_bindings_ignore_catalog_status(self):
        releases = [{"release_id": "r1", "version": "1.0", "bindings": [
            binding("a", True, 1),
            binding("b", True, 2),
            binding("c", False, 3),
        ]}]
        artifacts = [
            artifact("a", 12, status="staged"),
            artifact("b", 20, status="hold"),
            artifact("c", 8),
        ]
        rows = build_rows(releases, artifacts, "r1")
        self.assertEqual([row["artifact_id"] for row in rows], ["a", "b"])

    def test_bindings_sort_by_priority_and_keep_binding_order_on_ties(self):
        releases = [{"release_id": "r1", "version": "1.0", "bindings": [
            binding("a", True, 5),
            binding("b", True, 1),
            binding("c", True, 5),
        ]}]
        artifacts = [artifact("a", 1), artifact("b", 2), artifact("c", 3)]
        rows = build_rows(releases, artifacts, "r1")
        self.assertEqual([row["artifact_id"] for row in rows], ["b", "a", "c"])

    def test_selection_is_release_local(self):
        releases = [
            {"release_id": "r1", "version": "1.0", "bindings": [binding("a", True, 9)]},
            {"release_id": "r2", "version": "2.0", "bindings": [binding("a", True, 1)]},
        ]
        artifacts = [artifact("a", 5)]
        rows = build_rows(releases, artifacts, "r2")
        self.assertEqual(rows[0]["release_id"], "r2")
        self.assertEqual(rows[0]["version"], "2.0")
        self.assertEqual(rows[0]["priority"], 1)

    def test_unknown_release_fails(self):
        with self.assertRaises(ValueError):
            build_manifest([], [], "missing")

    def test_unknown_artifact_fails_even_when_binding_is_disabled(self):
        releases = [{"release_id": "r1", "version": "1.0", "bindings": [
            binding("missing", False, 1),
        ]}]
        with self.assertRaises(ValueError):
            build_rows(releases, [], "r1")

    def test_manifest_rows_have_required_fields(self):
        releases = [{"release_id": "r1", "version": "1.0", "bindings": [binding("a", True, 7)]}]
        manifest = build_manifest(releases, [artifact("a", 12)], "r1")
        self.assertEqual(
            manifest["artifacts"][0],
            {
                "release_id": "r1",
                "version": "1.0",
                "artifact_id": "a",
                "path": "a.tar",
                "size_bytes": 12,
                "publisher": "p",
                "region": "west",
                "priority": 7,
            },
        )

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

    def test_rollout_plan_groups_by_region_in_row_order(self):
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

    def test_writer_creates_output_directory_and_writes_jsonl(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested" / "build"
            rows = [
                {
                    "release_id": "r1", "version": "1", "artifact_id": "a",
                    "path": "a.tar", "size_bytes": 12, "publisher": "p",
                    "region": "west", "priority": 1,
                }
            ]
            path = write_manifest(output, rows)
            self.assertEqual(path, output / "release_manifest.jsonl")
            self.assertEqual(load_jsonl(path), rows)
            self.assertTrue((output / "publisher_totals.json").is_file())
            self.assertTrue((output / "rollout_plan.json").is_file())

    def test_writer_removes_stale_json_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            stale = output / "release_manifest.json"
            stale.write_text("{}\n", encoding="utf-8")
            write_manifest(output, [])
            self.assertFalse(stale.exists())
            self.assertTrue((output / "release_manifest.jsonl").is_file())

    def test_summaries_are_derived_from_exact_final_jsonl_rows(self):
        releases = [{"release_id": "r1", "version": "1.0", "bindings": [
            binding("a", True, 2),
            binding("b", True, 1),
            binding("c", False, 3),
        ]}]
        artifacts = [
            artifact("a", 12, publisher="p", region="west", status="staged"),
            artifact("b", 20, publisher="q", region="east"),
            artifact("c", 8, publisher="p", region="west"),
        ]
        manifest = build_manifest(releases, artifacts, "r1")
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            write_manifest(output, manifest)
            rows = load_jsonl(output / "release_manifest.jsonl")
            self.assertEqual([row["artifact_id"] for row in rows], ["b", "a"])
            self.assertEqual(
                json.loads((output / "publisher_totals.json").read_text(encoding="utf-8")),
                publisher_totals(rows),
            )
            self.assertEqual(
                json.loads((output / "rollout_plan.json").read_text(encoding="utf-8")),
                rollout_plan(rows),
            )
            self.assertEqual(
                json.loads((output / "rollout_plan.json").read_text(encoding="utf-8"))["east"]["artifact_ids"],
                ["b"],
            )


if __name__ == "__main__":
    unittest.main()
