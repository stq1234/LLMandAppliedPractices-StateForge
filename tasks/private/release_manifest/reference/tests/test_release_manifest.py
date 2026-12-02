import json
import tempfile
import unittest
from pathlib import Path

from release_manifest.builder import build_rows
from release_manifest.writer import write_outputs


class ReleaseManifestTests(unittest.TestCase):
    def test_priority_order_and_release_binding_scope(self):
        releases = [{"release_id": "r1", "version": "1", "bindings": [
            {"artifact_id": "a", "enabled": True, "priority": 2},
            {"artifact_id": "b", "enabled": True, "priority": 1},
            {"artifact_id": "c", "enabled": False, "priority": 0},
        ]}]
        artifacts = [
            {"artifact_id": name, "path": name + ".tar", "size_bytes": 2, "publisher": "p", "region": "west", "status": "hold"}
            for name in ("a", "b", "c")
        ]
        rows = build_rows(releases, artifacts, "r1")
        self.assertEqual([row["artifact_id"] for row in rows], ["b", "a"])
        self.assertEqual(rows[0]["size_bytes"], 2)

    def test_summaries_and_legacy_cleanup(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            (output / "release_manifest.json").write_text("old", encoding="utf-8")
            rows = [{"release_id": "r", "version": "1", "artifact_id": "a", "path": "a.tar", "size_bytes": 7, "publisher": "team", "region": "west", "priority": 1}]
            write_outputs(output, rows)
            self.assertFalse((output / "release_manifest.json").exists())
            self.assertEqual(json.loads((output / "publisher_totals.json").read_text(encoding="utf-8")), {"team": {"artifact_count": 1, "total_bytes": 7}})


if __name__ == "__main__":
    unittest.main()
