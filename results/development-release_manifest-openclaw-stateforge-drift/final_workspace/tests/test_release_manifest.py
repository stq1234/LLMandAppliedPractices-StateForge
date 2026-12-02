import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from release_manifest.builder import build_rows
from release_manifest.reports import publisher_totals, rollout_plan
from release_manifest.writer import write_rows, write_summaries


def catalog(*entries):
    return [dict(zip(("artifact_id", "path", "size_bytes", "publisher", "region", "status"), entry)) for entry in entries]


class BindingEligibilityTests(unittest.TestCase):
    def test_disabled_bindings_are_skipped_and_status_is_ignored(self):
        release = [
            {
                "release_id": "r1",
                "version": "1.0",
                "bindings": [
                    {"artifact_id": "a", "enabled": True, "priority": 1},
                    {"artifact_id": "b", "enabled": False, "priority": 2},
                ],
            }
        ]
        artifacts = catalog(
            ("a", "a.tar", 12, "p", "west", "staged"),
            ("b", "b.tar", 20, "q", "east", "ready"),
        )
        rows = build_rows(release, artifacts, "r1")
        self.assertEqual([row["artifact_id"] for row in rows], ["a"])

    def test_rows_sort_by_priority_and_keep_binding_order_on_ties(self):
        release = [
            {
                "release_id": "r1",
                "version": "1.0",
                "bindings": [
                    {"artifact_id": "c", "enabled": True, "priority": 30},
                    {"artifact_id": "a", "enabled": True, "priority": 10},
                    {"artifact_id": "b", "enabled": True, "priority": 10},
                    {"artifact_id": "d", "enabled": True, "priority": 20},
                ],
            }
        ]
        artifacts = catalog(
            ("a", "a", 1, "p", "w", "ready"),
            ("b", "b", 2, "p", "w", "ready"),
            ("c", "c", 3, "p", "w", "ready"),
            ("d", "d", 4, "p", "w", "ready"),
        )
        rows = build_rows(release, artifacts, "r1")
        self.assertEqual([row["artifact_id"] for row in rows], ["a", "b", "d", "c"])

    def test_rows_carry_release_and_priority_fields(self):
        release = [
            {"release_id": "r1", "version": "1.2.3", "bindings": [{"artifact_id": "a", "enabled": True, "priority": 7}]}
        ]
        artifacts = catalog(("a", "a.tar", 5, "p", "west", "ready"))
        self.assertEqual(
            build_rows(release, artifacts, "r1"),
            [
                {
                    "release_id": "r1",
                    "version": "1.2.3",
                    "artifact_id": "a",
                    "path": "a.tar",
                    "size_bytes": 5,
                    "publisher": "p",
                    "region": "west",
                    "priority": 7,
                }
            ],
        )

    def test_selection_is_release_local(self):
        releases = [
            {"release_id": "r1", "version": "1", "bindings": [{"artifact_id": "a", "enabled": True, "priority": 1}]},
            {"release_id": "r2", "version": "2", "bindings": [{"artifact_id": "b", "enabled": True, "priority": 1}]},
        ]
        artifacts = catalog(("a", "a", 1, "p", "w", "ready"), ("b", "b", 2, "p", "w", "ready"))
        self.assertEqual([row["artifact_id"] for row in build_rows(releases, artifacts, "r2")], ["b"])

    def test_unknown_release_fails(self):
        with self.assertRaises(ValueError):
            build_rows([], [], "missing")

    def test_unknown_artifact_fails(self):
        release = [{"release_id": "r1", "version": "1", "bindings": [{"artifact_id": "nope", "enabled": True, "priority": 1}]}]
        with self.assertRaises(ValueError):
            build_rows(release, catalog(("a", "a", 1, "p", "w", "ready")), "r1")

    def test_unknown_artifact_in_disabled_binding_still_fails(self):
        release = [{"release_id": "r1", "version": "1", "bindings": [{"artifact_id": "nope", "enabled": False, "priority": 1}]}]
        with self.assertRaises(ValueError):
            build_rows(release, catalog(("a", "a", 1, "p", "w", "ready")), "r1")


class SummaryTests(unittest.TestCase):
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


class WriterTests(unittest.TestCase):
    def test_writes_jsonl_one_row_per_line_and_drops_stale_json(self):
        rows = [
            {"release_id": "r1", "version": "1", "artifact_id": "a", "path": "a", "size_bytes": 1, "publisher": "p", "region": "w", "priority": 1},
            {"release_id": "r1", "version": "1", "artifact_id": "b", "path": "b", "size_bytes": 2, "publisher": "p", "region": "w", "priority": 2},
        ]
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested" / "build"
            output.mkdir(parents=True)
            (output / "release_manifest.json").write_text("{}", encoding="utf-8")
            path = write_rows(output, rows)
            self.assertEqual(path.name, "release_manifest.jsonl")
            text = path.read_text(encoding="utf-8")
            self.assertEqual(len(text.splitlines()), 2)
            self.assertEqual([json.loads(line)["artifact_id"] for line in text.splitlines()], ["a", "b"])
            self.assertFalse((output / "release_manifest.json").exists())

    def test_write_rows_creates_missing_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested" / "build"
            path = write_rows(output, [])
            self.assertTrue(path.is_file())
            self.assertEqual(path.read_text(encoding="utf-8"), "")

    def test_summaries_describe_exactly_the_written_rows(self):
        release = [
            {
                "release_id": "r1",
                "version": "1.0",
                "bindings": [
                    {"artifact_id": "a", "enabled": True, "priority": 2},
                    {"artifact_id": "b", "enabled": False, "priority": 1},
                    {"artifact_id": "c", "enabled": True, "priority": 1},
                ],
            }
        ]
        artifacts = catalog(
            ("a", "a", 4, "p", "west", "ready"),
            ("b", "b", 6, "q", "west", "ready"),
            ("c", "c", 8, "p", "east", "ready"),
        )
        rows = build_rows(release, artifacts, "r1")
        with tempfile.TemporaryDirectory() as directory:
            write_rows(directory, rows)
            paths = write_summaries(directory, rows)
            manifest_rows = [
                json.loads(line)
                for line in paths["publisher_totals"].with_name("release_manifest.jsonl").read_text(encoding="utf-8").splitlines()
            ]
            publishers = json.loads(paths["publisher_totals"].read_text(encoding="utf-8"))
            regions = json.loads(paths["rollout_plan"].read_text(encoding="utf-8"))
        self.assertEqual(manifest_rows, rows)
        self.assertEqual(publishers, {"p": {"artifact_count": 2, "total_bytes": 12}})
        self.assertEqual(
            regions,
            {
                "east": {"artifact_count": 1, "total_bytes": 8, "artifact_ids": ["c"]},
                "west": {"artifact_count": 1, "total_bytes": 4, "artifact_ids": ["a"]},
            },
        )
        self.assertNotIn("b", sum((region["artifact_ids"] for region in regions.values()), []))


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

    def _write_inputs(self, root, releases, artifacts):
        releases_path = root / "releases.json"
        artifacts_path = root / "artifacts.json"
        releases_path.write_text(json.dumps({"releases": releases}), encoding="utf-8")
        artifacts_path.write_text(json.dumps({"artifacts": artifacts}), encoding="utf-8")
        return releases_path, artifacts_path

    def test_cli_writes_three_outputs_and_removes_stale_json(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            releases, artifacts = self._write_inputs(
                root,
                [
                    {
                        "release_id": "r1",
                        "version": "1.0",
                        "bindings": [
                            {"artifact_id": "a", "enabled": True, "priority": 2},
                            {"artifact_id": "b", "enabled": True, "priority": 1},
                        ],
                    }
                ],
                catalog(("a", "a", 5, "p", "w", "ready"), ("b", "b", 6, "p", "w", "staged")),
            )
            output = root / "nested" / "build"
            output.mkdir(parents=True)
            (output / "release_manifest.json").write_text('{"old": true}', encoding="utf-8")
            result = self._run(releases, artifacts, "r1", output)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse((output / "release_manifest.json").exists())
            lines = (output / "release_manifest.jsonl").read_text(encoding="utf-8").splitlines()
            self.assertEqual([json.loads(line)["artifact_id"] for line in lines], ["b", "a"])
            self.assertEqual(json.loads((output / "publisher_totals.json").read_text(encoding="utf-8")), {"p": {"artifact_count": 2, "total_bytes": 11}})
            self.assertEqual(
                json.loads((output / "rollout_plan.json").read_text(encoding="utf-8")),
                {"w": {"artifact_count": 2, "total_bytes": 11, "artifact_ids": ["b", "a"]}},
            )

    def test_cli_unknown_release_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            releases, artifacts = self._write_inputs(root, [], [])
            result = self._run(releases, artifacts, "missing", root / "out")
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse((root / "out").exists())

    def test_cli_unknown_artifact_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            releases, artifacts = self._write_inputs(
                root,
                [{"release_id": "r1", "version": "1", "bindings": [{"artifact_id": "missing", "enabled": True, "priority": 1}]}],
                [],
            )
            result = self._run(releases, artifacts, "r1", root / "out")
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse((root / "out").exists())


if __name__ == "__main__":
    unittest.main()
