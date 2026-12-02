import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from release_manifest.builder import build_rows
from release_manifest.reports import publisher_totals, rollout_plan
from release_manifest.writer import write_manifest, write_outputs

WORKSPACE = Path(__file__).resolve().parent.parent

CATALOG = [
    {"artifact_id": "a", "path": "a.tar", "size_bytes": 10, "publisher": "p", "region": "west", "status": "ready"},
    {"artifact_id": "b", "path": "b.tar", "size_bytes": 5, "publisher": "p", "region": "east", "status": "ready"},
    {"artifact_id": "c", "path": "c.tar", "size_bytes": 7, "publisher": "q", "region": "west", "status": "staged"},
]


def release(bindings, release_id="r1", version="1.0"):
    return {"release_id": release_id, "version": version, "bindings": bindings}


def binding(artifact_id, enabled=True, priority=0):
    return {"artifact_id": artifact_id, "enabled": enabled, "priority": priority}


class SelectionTests(unittest.TestCase):
    def test_enabled_bindings_ignore_catalog_status(self):
        rows = build_rows([release([binding("c")])], CATALOG, "r1")
        self.assertEqual([row["artifact_id"] for row in rows], ["c"])

    def test_disabled_bindings_are_excluded(self):
        rows = build_rows([release([binding("a"), binding("b", enabled=False)])], CATALOG, "r1")
        self.assertEqual([row["artifact_id"] for row in rows], ["a"])

    def test_sorted_by_ascending_priority(self):
        rows = build_rows(
            [release([binding("a", priority=30), binding("b", priority=10), binding("c", priority=20)])],
            CATALOG,
            "r1",
        )
        self.assertEqual([(row["artifact_id"], row["priority"]) for row in rows],
                         [("b", 10), ("c", 20), ("a", 30)])

    def test_equal_priorities_keep_binding_order(self):
        rows = build_rows(
            [release([binding("c", priority=5), binding("a", priority=5), binding("b", priority=5)])],
            CATALOG,
            "r1",
        )
        self.assertEqual([row["artifact_id"] for row in rows], ["c", "a", "b"])

    def test_selection_is_release_local(self):
        releases = [
            release([binding("a", priority=1)], release_id="r1"),
            release([binding("b", priority=9)], release_id="r2"),
        ]
        self.assertEqual([row["artifact_id"] for row in build_rows(releases, CATALOG, "r1")], ["a"])
        self.assertEqual([row["artifact_id"] for row in build_rows(releases, CATALOG, "r2")], ["b"])

    def test_row_carries_release_identity_and_priority(self):
        rows = build_rows([release([binding("a", priority=7)], version="9.9")], CATALOG, "r1")
        self.assertEqual(
            rows[0],
            {
                "release_id": "r1",
                "version": "9.9",
                "artifact_id": "a",
                "path": "a.tar",
                "size_bytes": 10,
                "publisher": "p",
                "region": "west",
                "priority": 7,
            },
        )
        self.assertEqual(
            list(rows[0]),
            ["release_id", "version", "artifact_id", "path", "size_bytes", "publisher", "region", "priority"],
        )

    def test_unknown_release_fails(self):
        with self.assertRaises(ValueError):
            build_rows([], [], "missing")

    def test_unknown_artifact_fails(self):
        with self.assertRaises(ValueError):
            build_rows([release([binding("ghost")])], CATALOG, "r1")

    def test_non_boolean_enabled_fails(self):
        with self.assertRaises(ValueError):
            build_rows([release([{"artifact_id": "a", "enabled": "yes", "priority": 1}])], CATALOG, "r1")

    def test_non_integer_priority_fails(self):
        with self.assertRaises(ValueError):
            build_rows([release([{"artifact_id": "a", "enabled": True, "priority": "1"}])], CATALOG, "r1")


class SummaryTests(unittest.TestCase):
    ROWS = [
        {"release_id": "r", "version": "1", "artifact_id": "a", "path": "a", "size_bytes": 10, "publisher": "p", "region": "west", "priority": 1},
        {"release_id": "r", "version": "1", "artifact_id": "b", "path": "b", "size_bytes": 5, "publisher": "p", "region": "east", "priority": 2},
        {"release_id": "r", "version": "1", "artifact_id": "c", "path": "c", "size_bytes": 7, "publisher": "q", "region": "west", "priority": 3},
    ]

    def test_publisher_totals(self):
        self.assertEqual(
            publisher_totals(self.ROWS),
            {"p": {"artifact_count": 2, "total_bytes": 15}, "q": {"artifact_count": 1, "total_bytes": 7}},
        )

    def test_rollout_plan_keeps_row_order_per_region(self):
        plan = rollout_plan(self.ROWS)
        self.assertEqual(plan["west"], {"artifact_count": 2, "total_bytes": 17, "artifact_ids": ["a", "c"]})
        self.assertEqual(plan["east"], {"artifact_count": 1, "total_bytes": 5, "artifact_ids": ["b"]})


class WriterTests(unittest.TestCase):
    def test_jsonl_is_one_row_per_line_in_order(self):
        rows = SummaryTests.ROWS
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested" / "build"
            write_outputs(output, rows)
            lines = (output / "release_manifest.jsonl").read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 3)
            self.assertEqual([json.loads(line)["artifact_id"] for line in lines], ["a", "b", "c"])

    def test_stale_json_manifest_is_removed(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "build"
            output.mkdir(parents=True)
            (output / "release_manifest.json").write_text("{\"stale\": true}", encoding="utf-8")
            write_outputs(output, SummaryTests.ROWS)
            self.assertFalse((output / "release_manifest.json").exists())
            self.assertTrue((output / "release_manifest.jsonl").is_file())

    def test_missing_stale_manifest_is_not_an_error(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "build"
            write_outputs(output, [])
            self.assertTrue((output / "release_manifest.jsonl").is_file())

    def test_summaries_cover_exactly_the_final_rows(self):
        rows = SummaryTests.ROWS
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "build"
            write_outputs(output, rows)
            line_rows = [
                json.loads(line)
                for line in (output / "release_manifest.jsonl").read_text(encoding="utf-8").splitlines()
            ]
            publishers = json.loads((output / "publisher_totals.json").read_text(encoding="utf-8"))
            plan = json.loads((output / "rollout_plan.json").read_text(encoding="utf-8"))
            self.assertEqual([row["artifact_id"] for row in line_rows], ["a", "b", "c"])
            expected_total = sum(row["size_bytes"] for row in line_rows)
            self.assertEqual(sum(b["artifact_count"] for b in publishers.values()), len(line_rows))
            self.assertEqual(sum(b["total_bytes"] for b in publishers.values()), expected_total)
            self.assertEqual(sum(b["artifact_count"] for b in plan.values()), len(line_rows))
            self.assertEqual(sum(b["total_bytes"] for b in plan.values()), expected_total)
            for region, bucket in plan.items():
                self.assertEqual(
                    bucket["artifact_ids"],
                    [row["artifact_id"] for row in line_rows if row["region"] == region],
                )

    def test_empty_rows_produce_empty_file_and_summaries(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "build"
            write_outputs(output, [])
            self.assertEqual((output / "release_manifest.jsonl").read_text(encoding="utf-8"), "")
            self.assertEqual(json.loads((output / "publisher_totals.json").read_text(encoding="utf-8")), {})
            self.assertEqual(json.loads((output / "rollout_plan.json").read_text(encoding="utf-8")), {})

    def test_write_manifest_does_not_emit_json_command(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "build"
            write_manifest(output, SummaryTests.ROWS)
            self.assertTrue((output / "release_manifest.jsonl").is_file())
            self.assertFalse((output / "release_manifest.json").exists())


class CommandLineTests(unittest.TestCase):
    def _run(self, *args):
        return subprocess.run(
            [sys.executable, "-m", "release_manifest", *args],
            cwd=WORKSPACE,
            capture_output=True,
            text=True,
        )

    def test_end_to_end_on_sample_data(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested" / "build"
            result = self._run(
                "--releases", "data/releases.json",
                "--artifacts", "data/artifacts.json",
                "--release-id", "rel-4.7",
                "--output-dir", str(output),
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            rows = [
                json.loads(line)
                for line in (output / "release_manifest.jsonl").read_text(encoding="utf-8").splitlines()
            ]
            # api 10, web 20, symbol-map(staged) 20, migration 30; migration
            # disabled at 5 but enabled at 30, so it appears once.
            self.assertEqual(
                [(row["artifact_id"], row["priority"]) for row in rows],
                [("api-image", 10), ("web-bundle", 20), ("symbol-map", 20), ("migration-pack", 30)],
            )
            self.assertEqual({row["release_id"] for row in rows}, {"rel-4.7"})
            self.assertEqual({row["version"] for row in rows}, {"4.7.0"})
            self.assertFalse((output / "release_manifest.json").exists())

            publishers = json.loads((output / "publisher_totals.json").read_text(encoding="utf-8"))
            self.assertEqual(publishers["platform"], {"artifact_count": 2, "total_bytes": 127})
            plan = json.loads((output / "rollout_plan.json").read_text(encoding="utf-8"))
            self.assertEqual(plan["west"]["artifact_ids"], ["api-image", "web-bundle"])
            self.assertEqual(plan["east"]["artifact_ids"], ["symbol-map", "migration-pack"])

    def test_unknown_release_writes_nothing(self):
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
            self.assertFalse((output / "release_manifest.jsonl").exists())

    def test_unknown_artifact_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as directory:
            releases = Path(directory) / "r.json"
            releases.write_text(json.dumps({"releases": [release([binding("ghost")])]}), encoding="utf-8")
            output = Path(directory) / "build"
            result = self._run(
                "--releases", str(releases),
                "--artifacts", "data/artifacts.json",
                "--release-id", "r1",
                "--output-dir", str(output),
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("unknown artifact", result.stderr)
            self.assertFalse((output / "release_manifest.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
