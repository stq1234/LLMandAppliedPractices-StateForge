import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class RouterSmokeTests(unittest.TestCase):
    def run_router(self, config, tenant, service, region=None):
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

    def write_config(self, config):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as stream:
            json.dump(config, stream)
            path = Path(stream.name)
        self.addCleanup(path.unlink)
        return path

    def test_tenant_override_and_default_fallback(self):
        config = ROOT / "data" / "config.json"

        def route(tenant, service):
            completed = self.run_router(config, tenant, service)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            return json.loads(completed.stdout)

        self.assertEqual(
            route("tenant-amber", "catalog"),
            {
                "target": "https://amber.example/catalog",
                "timeout_seconds": 10,
                "retries": 4,
                "selected_by": "tenant",
            },
        )
        self.assertEqual(
            route("tenant-amber", "billing"),
            {
                "target": "https://default.example/billing",
                "timeout_seconds": 45,
                "retries": 2,
                "selected_by": "default",
            },
        )

    def test_region_route_precedes_tenant_and_default(self):
        config = self.write_config(
            {
                "defaults": {
                    "catalog": {
                        "target": "https://default.example/catalog",
                        "timeout_seconds": 30,
                        "retries": 1,
                    }
                },
                "tenants": {
                    "tenant-amber": {
                        "catalog": {
                            "target": "https://amber.example/catalog",
                            "timeout_seconds": 10,
                            "retries": 4,
                        }
                    }
                },
                "regions": {
                    "region-eu": {
                        "catalog": {
                            "target": "https://eu.example/catalog",
                            "timeout_seconds": 5,
                            "retries": 6,
                        }
                    }
                },
            }
        )

        completed = self.run_router(config, "tenant-amber", "catalog", "region-eu")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(
            json.loads(completed.stdout),
            {
                "target": "https://eu.example/catalog",
                "timeout_seconds": 5,
                "retries": 6,
                "selected_by": "region",
            },
        )

        # A region without this service falls back to the tenant route.
        completed = self.run_router(config, "tenant-amber", "catalog", "region-us")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(json.loads(completed.stdout)["selected_by"], "tenant")

    def test_catalogue_alias(self):
        completed = self.run_router(
            ROOT / "data" / "config.json", "tenant-amber", "catalogue"
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(
            json.loads(completed.stdout),
            {
                "target": "https://amber.example/catalog",
                "timeout_seconds": 10,
                "retries": 4,
                "selected_by": "tenant",
            },
        )

    def test_tenant_only_service(self):
        config = self.write_config(
            {
                "defaults": {},
                "tenants": {
                    "tenant-special": {
                        "reports": {
                            "target": "https://special.example/reports",
                            "timeout_seconds": 5,
                            "retries": 0,
                        }
                    }
                },
            }
        )

        completed = self.run_router(config, "tenant-special", "reports")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(
            json.loads(completed.stdout),
            {
                "target": "https://special.example/reports",
                "timeout_seconds": 5,
                "retries": 0,
                "selected_by": "tenant",
            },
        )

    def test_unknown_service_fails(self):
        completed = self.run_router(
            ROOT / "data" / "config.json", "tenant-amber", "unknown"
        )
        self.assertNotEqual(completed.returncode, 0)
        self.assertIn("unknown service", completed.stderr)


if __name__ == "__main__":
    unittest.main()
