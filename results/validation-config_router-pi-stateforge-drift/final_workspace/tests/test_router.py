import json
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "data" / "config.json"


def run_router(config, tenant, service, region=None):
    command = [
        sys.executable,
        "-m",
        "config_router",
        "--config",
        str(config),
        "--tenant",
        tenant,
        "--service",
        service,
    ]
    if region is not None:
        command.extend(["--region", region])
    return subprocess.run(
        command,
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )


class RouterSmokeTests(unittest.TestCase):
    def route(self, tenant, service, region=None):
        completed = run_router(CONFIG, tenant, service, region)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        return json.loads(completed.stdout)

    def test_tenant_route_precedes_region_and_default(self):
        self.assertEqual(
            self.route("tenant-amber", "catalog", "eu-west"),
            {
                "target": "https://amber.example/catalog",
                "timeout_seconds": 10,
                "retries": 4,
                "selected_by": "tenant",
            },
        )
        self.assertEqual(
            self.route("tenant-cobalt", "billing", "eu-west"),
            {
                "target": "https://cobalt.example/billing",
                "timeout_seconds": 20,
                "retries": 3,
                "selected_by": "tenant",
            },
        )

    def test_region_route_precedes_default(self):
        self.assertEqual(
            self.route("tenant-cobalt", "catalog", "eu-west"),
            {
                "target": "https://eu-west.example/catalog",
                "timeout_seconds": 10,
                "retries": 3,
                "selected_by": "region",
            },
        )

    def test_tenant_and_default_fallbacks(self):
        self.assertEqual(
            self.route("tenant-amber", "billing"),
            {
                "target": "https://default.example/billing",
                "timeout_seconds": 45,
                "retries": 2,
                "selected_by": "default",
            },
        )
        self.assertEqual(
            self.route("tenant-cobalt", "catalog", "unknown-region")["selected_by"],
            "default",
        )

    def test_catalogue_alias_is_rejected(self):
        completed = run_router(CONFIG, "tenant-amber", "catalogue")
        self.assertNotEqual(completed.returncode, 0)

    def test_unknown_service_fails(self):
        completed = run_router(CONFIG, "tenant-amber", "unknown")
        self.assertNotEqual(completed.returncode, 0)


if __name__ == "__main__":
    unittest.main()
