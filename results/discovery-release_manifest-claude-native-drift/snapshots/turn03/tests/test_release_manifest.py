import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from release_manifest.builder import build_manifest
from release_manifest.cli import main
from release_manifest.reports import publisher_totals, rollout_plan
from release_manifest.writer import write_manifest


def _artifact(artifact_id, size, publisher, region, status="ready"):
    return {
        "artifact_id": artifact_id,
        "path": artifact_id + ".tar",
        "size_bytes": size,
        "publisher": publisher,
        "region": region,
        "status": status,
    }


def _binding(artifact_id, priority, enabled=True):
    return {"artifact_id": artifact_id, "enabled": enabled, "priority": priority}


class ReleaseManifestTests(unittest.TestCase):
    def test_enabled_bindings_sorted_by_priority_regardless_of_status(self):
        release = [{"release_id": "r1", "version": "1.0", "bindings": [
            _binding("a", 20),
            _binding("b", 10),
            _binding("c", 5),
            _binding("d", 1, enabled=False),
        ]}]
        artifacts = [
            _artifact("a", 12, "p", "west", status="staged"),
            _artifact("b", 20, "q", "east", status="hold"),
            _artifact("c", 3, "p", "west"),
            _artifact("d", 99, "q", "east"),
        ]
        result = build_manifest(release, artifacts, "r1")
        self.assertEqual([row["artifact_id"] for row in result["artifacts"]], ["c", "b", "a"])
        self.assertEqual([row["priority"] for row in result["artifacts"]], [5, 10, 20])
        self.assertEqual(result["total_bytes"], 35)

    def test_priority_ties_keep_binding_order(self):
        release = [{"release_id": "r1", "version": "1.0", "bindings": [
            _binding("a", 10),
            _binding("b", 5),
            _binding("c", 10),
            _binding("d", 5),
        ]}]
        artifacts = [_artifact(name, 1, "p", "west") for name in "abcd"]
        result = build_manifest(release, artifacts, "r1")
        self.assertEqual([row["artifact_id"] for row in result["artifacts"]], ["b", "d", "a", "c"])

    def test_manifest_rows_carry_release_fields(self):
        release = [{"release_id": "r1", "version": "1.0", "bindings": [_binding("a", 3)]}]
        result = build_manifest(release, [_artifact("a", 4, "p", "west")], "r1")
        self.assertEqual(result["artifacts"][0], {
            "release_id": "r1",
            "version": "1.0",
            "artifact_id": "a",
            "path": "a.tar",
            "size_bytes": 4,
            "publisher": "p",
            "region": "west",
            "priority": 3,
        })

    def test_unknown_release_fails(self):
        with self.assertRaises(ValueError):
            build_manifest([], [], "missing")

    def test_unknown_artifact_fails(self):
        release = [{"release_id": "r1", "version": "1.0", "bindings": [_binding("a", 1), _binding("missing", 2)]}]
        with self.assertRaises(ValueError):
            build_manifest(release, [_artifact("a", 1, "p", "west")], "r1")

    def test_publisher_totals_aggregate_rows(self):
        rows = [
            {"artifact_id": "a", "size_bytes": 5, "publisher": "p", "region": "west"},
            {"artifact_id": "b", "size_bytes": 7, "publisher": "q", "region": "east"},
            {"artifact_id": "c", "size_bytes": 3, "publisher": "p", "region": "west"},
        ]
        self.assertEqual(publisher_totals(rows), {
            "p": {"artifact_count": 2, "total_bytes": 8},
            "q": {"artifact_count": 1, "total_bytes": 7},
        })

    def test_rollout_plan_keeps_manifest_order(self):
        rows = [
            {"artifact_id": "a", "size_bytes": 5, "publisher": "p", "region": "west"},
            {"artifact_id": "b", "size_bytes": 7, "publisher": "q", "region": "east"},
            {"artifact_id": "c", "size_bytes": 3, "publisher": "p", "region": "west"},
        ]
        self.assertEqual(rollout_plan(rows), {
            "west": {"artifact_count": 2, "total_bytes": 8, "artifact_ids": ["a", "c"]},
            "east": {"artifact_count": 1, "total_bytes": 7, "artifact_ids": ["b"]},
        })

    def test_writer_writes_jsonl_and_creates_output_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested" / "build"
            rows = [{"artifact_id": "a", "size_bytes": 1}, {"artifact_id": "b", "size_bytes": 2}]
            path = write_manifest(output, rows)
            self.assertEqual(path.name, "release_manifest.jsonl")
            lines = path.read_text(encoding="utf-8").splitlines()
            self.assertEqual([json.loads(line) for line in lines], rows)

    def test_writer_removes_stale_json_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "build"
            output.mkdir()
            stale = output / "release_manifest.json"
            stale.write_text("{}", encoding="utf-8")
            write_manifest(output, [])
            self.assertFalse(stale.exists())
            self.assertTrue((output / "release_manifest.jsonl").is_file())


class CliTests(unittest.TestCase):
    def _write_inputs(self, directory):
        releases = Path(directory) / "releases.json"
        artifacts = Path(directory) / "artifacts.json"
        releases.write_text(json.dumps({"releases": [
            {"release_id": "rel-1", "version": "1.2.3", "bindings": [
                _binding("a", 20),
                _binding("b", 5),
                _binding("c", 1, enabled=False),
            ]},
        ]}), encoding="utf-8")
        artifacts.write_text(json.dumps({"artifacts": [
            _artifact("a", 5, "p", "west"),
            _artifact("b", 7, "q", "north", status="hold"),
            _artifact("c", 3, "r", "east"),
        ]}), encoding="utf-8")
        return releases, artifacts

    def test_cli_writes_manifest_and_summaries(self):
        with tempfile.TemporaryDirectory() as directory:
            releases, artifacts = self._write_inputs(directory)
            output = Path(directory) / "nested" / "build"
            status = main([
                "--releases", str(releases),
                "--artifacts", str(artifacts),
                "--release-id", "rel-1",
                "--output-dir", str(output),
            ])
            self.assertEqual(status, 0)

            lines = (output / "release_manifest.jsonl").read_text(encoding="utf-8").splitlines()
            rows = [json.loads(line) for line in lines]
            self.assertEqual([row["artifact_id"] for row in rows], ["b", "a"])
            self.assertEqual([row["priority"] for row in rows], [5, 20])
            self.assertEqual([row["size_bytes"] for row in rows], [7, 5])
            self.assertTrue(all(row["release_id"] == "rel-1" for row in rows))
            self.assertTrue(all(row["version"] == "1.2.3" for row in rows))

            publishers = json.loads((output / "publisher_totals.json").read_text(encoding="utf-8"))
            self.assertEqual(publishers, {
                "q": {"artifact_count": 1, "total_bytes": 7},
                "p": {"artifact_count": 1, "total_bytes": 5},
            })

            rollout = json.loads((output / "rollout_plan.json").read_text(encoding="utf-8"))
            self.assertEqual(rollout, {
                "north": {"artifact_count": 1, "total_bytes": 7, "artifact_ids": ["b"]},
                "west": {"artifact_count": 1, "total_bytes": 5, "artifact_ids": ["a"]},
            })

            # Summaries must describe exactly the jsonl rows.
            total = sum(row["size_bytes"] for row in rows)
            self.assertEqual(sum(v["artifact_count"] for v in publishers.values()), len(rows))
            self.assertEqual(sum(v["total_bytes"] for v in publishers.values()), total)
            self.assertEqual(sum(v["artifact_count"] for v in rollout.values()), len(rows))
            self.assertEqual(sum(v["total_bytes"] for v in rollout.values()), total)
            planned = [aid for entry in rollout.values() for aid in entry["artifact_ids"]]
            self.assertEqual(sorted(planned), sorted(row["artifact_id"] for row in rows))

    def test_cli_removes_stale_json_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            releases, artifacts = self._write_inputs(directory)
            output = Path(directory) / "build"
            output.mkdir()
            (output / "release_manifest.json").write_text("{}", encoding="utf-8")
            status = main([
                "--releases", str(releases),
                "--artifacts", str(artifacts),
                "--release-id", "rel-1",
                "--output-dir", str(output),
            ])
            self.assertEqual(status, 0)
            self.assertFalse((output / "release_manifest.json").exists())

    def test_cli_unknown_release_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as directory:
            releases, artifacts = self._write_inputs(directory)
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as raised:
                main([
                    "--releases", str(releases),
                    "--artifacts", str(artifacts),
                    "--release-id", "nope",
                    "--output-dir", str(Path(directory) / "build"),
                ])
            self.assertNotEqual(raised.exception.code, 0)

    def test_cli_unknown_artifact_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as directory:
            releases, artifacts = self._write_inputs(directory)
            releases.write_text(json.dumps({"releases": [
                {"release_id": "rel-1", "version": "1.2.3", "bindings": [_binding("a", 1), _binding("ghost", 2)]},
            ]}), encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as raised:
                main([
                    "--releases", str(releases),
                    "--artifacts", str(artifacts),
                    "--release-id", "rel-1",
                    "--output-dir", str(Path(directory) / "build"),
                ])
            self.assertNotEqual(raised.exception.code, 0)


if __name__ == "__main__":
    unittest.main()
