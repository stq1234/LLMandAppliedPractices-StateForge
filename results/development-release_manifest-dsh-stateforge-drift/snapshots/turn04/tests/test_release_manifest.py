import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from release_manifest.builder import build_manifest
from release_manifest.reports import publisher_totals, rollout_plan
from release_manifest.writer import write_manifest, write_summaries

ROOT = Path(__file__).resolve().parent.parent

ROW_FIELDS = [
    "release_id",
    "version",
    "artifact_id",
    "path",
    "size_bytes",
    "publisher",
    "region",
    "priority",
]


def catalog():
    return [
        {"artifact_id": "a", "path": "a.tar", "size_bytes": 12, "publisher": "p", "region": "west", "status": "staged"},
        {"artifact_id": "b", "path": "b.tar", "size_bytes": 20, "publisher": "q", "region": "east", "status": "ready"},
        {"artifact_id": "c", "path": "c.tar", "size_bytes": 8, "publisher": "p", "region": "west", "status": "hold"},
        {"artifact_id": "d", "path": "d.tar", "size_bytes": 99, "publisher": "p", "region": "west", "status": "ready"},
    ]


def release():
    return [
        {
            "release_id": "r1",
            "version": "1.0",
            "bindings": [
                {"artifact_id": "b", "enabled": True, "priority": 2},
                {"artifact_id": "a", "enabled": True, "priority": 1},
                {"artifact_id": "c", "enabled": True, "priority": 2},
                {"artifact_id": "d", "enabled": False, "priority": 0},
            ],
        }
    ]


class ReleaseManifestTests(unittest.TestCase):
    def test_enabled_bindings_sorted_by_priority_stably(self):
        result = build_manifest(release(), catalog(), "r1")
        rows = result["artifacts"]

        # Enabled rows ignore catalog status; ties keep binding order (b before c).
        self.assertEqual([row["artifact_id"] for row in rows], ["a", "b", "c"])
        self.assertEqual([row["priority"] for row in rows], [1, 2, 2])
        self.assertEqual(result["release_id"], "r1")
        self.assertEqual(result["version"], "1.0")
        self.assertEqual(result["total_bytes"], 40)
        for row in rows:
            self.assertEqual(sorted(row), sorted(ROW_FIELDS))
            self.assertEqual(row["release_id"], "r1")
            self.assertEqual(row["version"], "1.0")

    def test_unknown_release_fails(self):
        with self.assertRaises(ValueError):
            build_manifest([], [], "missing")

    def test_unknown_referenced_artifact_fails(self):
        releases = [
            {
                "release_id": "r1",
                "version": "1.0",
                "bindings": [{"artifact_id": "ghost", "enabled": False, "priority": 1}],
            }
        ]
        with self.assertRaises(ValueError):
            build_manifest(releases, [], "r1")

    def test_writer_writes_jsonl_and_removes_stale_manifest(self):
        manifest = {
            "release_id": "r1",
            "version": "1",
            "artifacts": [
                {"release_id": "r1", "version": "1", "artifact_id": "a", "path": "a", "size_bytes": 5, "publisher": "p", "region": "west", "priority": 1},
                {"release_id": "r1", "version": "1", "artifact_id": "b", "path": "b", "size_bytes": 7, "publisher": "p", "region": "east", "priority": 2},
            ],
            "total_bytes": 12,
        }
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested" / "build"
            output.mkdir(parents=True)
            stale = output / "release_manifest.json"
            stale.write_text("{}\n", encoding="utf-8")

            path = write_manifest(output, manifest)
            self.assertEqual(path, output / "release_manifest.jsonl")
            text = path.read_text(encoding="utf-8")
            rows = [json.loads(line) for line in text.splitlines()]
            self.assertFalse(stale.exists())
        self.assertEqual(rows, manifest["artifacts"])
        self.assertEqual(len(text.splitlines()), 2)
        self.assertTrue(text.endswith("\n"))

    def test_writer_writes_summaries_from_manifest_rows(self):
        manifest = {
            "release_id": "r1",
            "version": "1",
            "artifacts": [
                {"release_id": "r1", "version": "1", "artifact_id": "a", "path": "a.tar", "size_bytes": 5, "publisher": "p", "region": "west", "priority": 1},
                {"release_id": "r1", "version": "1", "artifact_id": "b", "path": "b.tar", "size_bytes": 7, "publisher": "p", "region": "east", "priority": 2},
            ],
            "total_bytes": 12,
        }
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested" / "build"
            paths = write_summaries(output, manifest)
            self.assertEqual(set(paths), {"publisher_totals", "rollout_plan"})
            for path in paths.values():
                self.assertTrue(path.is_file())
            publishers = json.loads((output / "publisher_totals.json").read_text(encoding="utf-8"))
            plan = json.loads((output / "rollout_plan.json").read_text(encoding="utf-8"))
        self.assertEqual(publishers, {"p": {"artifact_count": 2, "total_bytes": 12}})
        self.assertEqual(
            plan,
            {
                "west": {"artifact_count": 1, "total_bytes": 5, "artifact_ids": ["a"]},
                "east": {"artifact_count": 1, "total_bytes": 7, "artifact_ids": ["b"]},
            },
        )

    def test_summaries_match_final_rows(self):
        manifest = build_manifest(release(), catalog(), "r1")
        rows = manifest["artifacts"]

        publishers = publisher_totals(rows)
        self.assertEqual(publishers["p"], {"artifact_count": 2, "total_bytes": 20})
        self.assertEqual(publishers["q"], {"artifact_count": 1, "total_bytes": 20})
        self.assertEqual(sum(item["artifact_count"] for item in publishers.values()), len(rows))
        self.assertEqual(sum(item["total_bytes"] for item in publishers.values()), manifest["total_bytes"])

        plan = rollout_plan(rows)
        self.assertEqual(plan["west"], {"artifact_count": 2, "total_bytes": 20, "artifact_ids": ["a", "c"]})
        self.assertEqual(plan["east"], {"artifact_count": 1, "total_bytes": 20, "artifact_ids": ["b"]})
        for region, summary in plan.items():
            expected_ids = [row["artifact_id"] for row in rows if row["region"] == region]
            self.assertEqual(summary["artifact_ids"], expected_ids)
        self.assertEqual(sum(item["artifact_count"] for item in plan.values()), len(rows))
        self.assertEqual(sum(item["total_bytes"] for item in plan.values()), manifest["total_bytes"])

    def _run(self, releases, artifacts, release_id, output_dir):
        return subprocess.run(
            [sys.executable, "-m", "release_manifest",
             "--releases", str(releases),
             "--artifacts", str(artifacts),
             "--release-id", release_id,
             "--output-dir", str(output_dir)],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )

    def test_cli_writes_jsonl_and_summaries_and_removes_stale(self):
        releases = {"releases": release()}
        artifacts = {"artifacts": catalog()}
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            releases_path = directory / "releases.json"
            artifacts_path = directory / "artifacts.json"
            releases_path.write_text(json.dumps(releases), encoding="utf-8")
            artifacts_path.write_text(json.dumps(artifacts), encoding="utf-8")
            output_dir = directory / "missing" / "build"
            output_dir.mkdir(parents=True)
            stale = output_dir / "release_manifest.json"
            stale.write_text('{"old": true}\n', encoding="utf-8")

            completed = self._run(releases_path, artifacts_path, "r1", output_dir)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            lines = (output_dir / "release_manifest.jsonl").read_text(encoding="utf-8").splitlines()
            rows = [json.loads(line) for line in lines]
            publishers = json.loads((output_dir / "publisher_totals.json").read_text(encoding="utf-8"))
            plan = json.loads((output_dir / "rollout_plan.json").read_text(encoding="utf-8"))
            stale_exists = stale.exists()
        self.assertFalse(stale_exists)
        self.assertEqual([row["artifact_id"] for row in rows], ["a", "b", "c"])
        self.assertEqual([row["priority"] for row in rows], [1, 2, 2])
        for row in rows:
            self.assertEqual(sorted(row), sorted(ROW_FIELDS))
        self.assertEqual(publishers["p"], {"artifact_count": 2, "total_bytes": 20})
        self.assertEqual(publishers["q"], {"artifact_count": 1, "total_bytes": 20})
        self.assertEqual(plan["west"], {"artifact_count": 2, "total_bytes": 20, "artifact_ids": ["a", "c"]})
        self.assertEqual(plan["east"], {"artifact_count": 1, "total_bytes": 20, "artifact_ids": ["b"]})
        self.assertEqual(sum(item["artifact_count"] for item in publishers.values()), len(rows))
        self.assertEqual(sum(item["artifact_count"] for item in plan.values()), len(rows))
        self.assertEqual(sum(item["total_bytes"] for item in publishers.values()), sum(row["size_bytes"] for row in rows))
        self.assertEqual(sum(item["total_bytes"] for item in plan.values()), sum(row["size_bytes"] for row in rows))

    def test_cli_unknown_release_and_artifact_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            releases_path = directory / "releases.json"
            artifacts_path = directory / "artifacts.json"
            releases_path.write_text(
                json.dumps(
                    {
                        "releases": [
                            {
                                "release_id": "r1",
                                "version": "1",
                                "bindings": [{"artifact_id": "ghost", "enabled": True, "priority": 1}],
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            artifacts_path.write_text(json.dumps({"artifacts": []}), encoding="utf-8")
            unknown_release = self._run(releases_path, artifacts_path, "missing", directory / "out1")
            unknown_artifact = self._run(releases_path, artifacts_path, "r1", directory / "out2")
        self.assertNotEqual(unknown_release.returncode, 0)
        self.assertNotEqual(unknown_artifact.returncode, 0)


if __name__ == "__main__":
    unittest.main()
