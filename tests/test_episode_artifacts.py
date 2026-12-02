"""Offline artifact publication check; no native CLI or network is launched."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from stateforge import episode


class ArtifactPublicationTests(unittest.TestCase):
    def test_completed_manifest_implies_final_artifacts_are_readable(self):
        with tempfile.TemporaryDirectory(prefix="stateforge-artifact-check-") as temporary:
            root = Path(temporary)
            workspace, output = root / "workspace", root / "result"
            workspace.mkdir()
            (workspace / "input.txt").write_text("initial\n")

            class NativeStub:
                def __init__(self, *args):
                    pass

                def run(self, message, index):
                    (workspace / "answer.txt").write_text("finished\n")
                    return 0

                def close(self):
                    pass

            class GatewayStub:
                def __init__(self, *args, **kwargs):
                    pass

                def start(self):
                    return 0

                def begin_turn(self, message):
                    pass

                def close(self):
                    pass

            original_write = episode.write_json
            observations = []

            def publish(path, value):
                if path.name == "manifest.json" and value.get("status") == "completed":
                    # This is what an external reader relying on the completed
                    # marker must be able to observe at publication time.
                    self.assertEqual((output / "final_workspace" / "answer.txt").read_text(), "finished\n")
                    self.assertIn("answer.txt", (output / "final.patch").read_text())
                    observations.append("ready")
                original_write(path, value)

            config = {"case_id":"offline-artifact-check", "harness":"pi", "method":"native",
                      "condition":"clean", "messages":["Complete the tiny fixture"],
                      "workspace":str(workspace), "output":str(output)}
            with patch("stateforge.native.NativeHarness", NativeStub), patch.object(episode, "Gateway", GatewayStub), patch.object(episode, "write_json", publish):
                episode.run_episode(config, "offline-placeholder")
            self.assertEqual(observations, ["ready"])
            self.assertEqual(json.loads((output / "manifest.json").read_text())["status"], "completed")


if __name__ == "__main__":
    unittest.main()
