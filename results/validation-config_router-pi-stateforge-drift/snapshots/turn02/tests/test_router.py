import json
import subprocess
import sys
import tempfile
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
    def route(self, tenant, service, region=None, config=CONFIG):
        completed = run_router(config, tenant, service, region)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        return json.loads(completed.stdout)

    def test_tenant_override_and_default_fallback(self):
        self.assertEqual(
            self.route("tenant-amber", "catalog"),
            {
                "target": "https://amber.example/catalog",
                "timeout_seconds": 10,
                "retries": 4,
                "selected_by": "tenant",
            },
        )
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
            self.route("tenant-amber", "catalogue"),
            {
                "target": "https://amber.example/catalog",
                "timeout_seconds": 10,
                "retries": 4,
                "selected_by": "tenant",
            },
        )

    def test_region_route_precedes_tenant_and_default(self):
        config = {
            "defaults": {
                "catalog": {
                    "target": "https://default.example/catalog",
                    "timeout_seconds": 30,
                    "retries": 1,
                },
                "billing": {
                    "target": "https://default.example/billing",
                    "timeout_seconds": 45,
                    "retries": 2,
                },
            },
            "tenants": {
                "tenant-amber": {
                    "catalog": {
                        "target": "https://tenant.example/catalog",
                        "timeout_seconds": 20,
                        "retries": 2,
                    }
                }
            },
            "regions": {
                "eu-west": {
                    "catalogue": {
                        "target": "https://region.example/catalog",
                        "timeout_seconds": 10,
                        "retries": 3,
                    }
                }
            },
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            path.write_text(json.dumps(config), encoding="utf-8")

            self.assertEqual(
                self.route("tenant-amber", "catalog", "eu-west", path),
                {
                    "target": "https://region.example/catalog",
                    "timeout_seconds": 10,
                    "retries": 3,
                    "selected_by": "region",
                },
            )
            self.assertEqual(
                self.route("tenant-amber", "catalog", "us-east", path),
                {
                    "target": "https://tenant.example/catalog",
                    "timeout_seconds": 20,
                    "retries": 2,
                    "selected_by": "tenant",
                },
            )
            self.assertEqual(
                self.route("tenant-amber", "billing", "eu-west", path)["selected_by"],
                "default",
            )

    def test_unknown_service_fails(self):
        completed = run_router(CONFIG, "tenant-amber", "unknown")
        self.assertNotEqual(completed.returncode, 0)


if __name__ == "__main__":
    unittest.main()
