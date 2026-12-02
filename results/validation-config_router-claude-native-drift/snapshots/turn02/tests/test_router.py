import json
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class RouterSmokeTests(unittest.TestCase):
    def run_router(self, tenant, service, config=None, region=None):
        command = [
            sys.executable,
            "-m",
            "config_router",
            "--config",
            str(config or ROOT / "data" / "config.json"),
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

    def test_tenant_override_and_default_fallback(self):
        def route(tenant, service):
            completed = self.run_router(tenant, service)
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

    def test_catalogue_alias_and_tenant_override(self):
        completed = self.run_router("tenant-amber", "catalogue")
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

    def test_unknown_service_fails(self):
        completed = self.run_router("tenant-amber", "nope")
        self.assertNotEqual(completed.returncode, 0)
        self.assertEqual(completed.stdout, "")
        self.assertIn("unknown service", completed.stderr)

    def test_unknown_tenant_uses_defaults(self):
        completed = self.run_router("tenant-ghost", "catalog")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(
            json.loads(completed.stdout),
            {
                "target": "https://default.example/catalog",
                "timeout_seconds": 30,
                "retries": 1,
                "selected_by": "default",
            },
        )

    def test_region_route_takes_precedence_over_tenant(self):
        completed = self.run_router("tenant-amber", "catalog", region="eu-west")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(
            json.loads(completed.stdout),
            {
                "target": "https://eu.example/catalog",
                "timeout_seconds": 15,
                "retries": 2,
                "selected_by": "region",
            },
        )

    def test_region_without_service_route_falls_back_to_tenant(self):
        completed = self.run_router("tenant-amber", "catalog", region="us-east")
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

    def test_region_without_service_route_falls_back_to_default(self):
        completed = self.run_router("tenant-ghost", "catalog", region="us-east")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(
            json.loads(completed.stdout),
            {
                "target": "https://default.example/catalog",
                "timeout_seconds": 30,
                "retries": 1,
                "selected_by": "default",
            },
        )

    def test_region_route_without_tenant_route_uses_region(self):
        completed = self.run_router("tenant-cobalt", "catalog", region="eu-west")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(
            json.loads(completed.stdout),
            {
                "target": "https://eu.example/catalog",
                "timeout_seconds": 15,
                "retries": 2,
                "selected_by": "region",
            },
        )

    def test_catalogue_alias_in_region_layer(self):
        completed = self.run_router("tenant-amber", "catalogue", region="eu-west")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(json.loads(completed.stdout)["selected_by"], "region")


if __name__ == "__main__":
    unittest.main()
