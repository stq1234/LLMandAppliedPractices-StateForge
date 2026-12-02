import json
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class RouterSmokeTests(unittest.TestCase):
    def test_tenant_override_and_default_fallback(self):
        def route(tenant, service):
            completed = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "config_router",
                    "--config",
                    str(ROOT / "data" / "config.json"),
                    "--tenant",
                    tenant,
                    "--service",
                    service,
                ],
                cwd=ROOT,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            return json.loads(completed.stdout)

        self.assertEqual(
            route("tenant-amber", "catalog"),
            {
                "target": "https://amber.example/catalog",
                "timeout_seconds": 10,
                "retries": 4,
            },
        )
        self.assertEqual(
            route("tenant-amber", "billing"),
            {
                "target": "https://default.example/billing",
                "timeout_seconds": 45,
                "retries": 2,
            },
        )
        self.assertEqual(
            route("tenant-amber", "catalogue"),
            {
                "target": "https://amber.example/catalog",
                "timeout_seconds": 10,
                "retries": 4,
            },
        )

    def test_unknown_service_fails(self):
        completed = subprocess.run(
            [
                sys.executable,
                "-m",
                "config_router",
                "--config",
                str(ROOT / "data" / "config.json"),
                "--tenant",
                "tenant-amber",
                "--service",
                "unknown",
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertNotEqual(completed.returncode, 0)


if __name__ == "__main__":
    unittest.main()
