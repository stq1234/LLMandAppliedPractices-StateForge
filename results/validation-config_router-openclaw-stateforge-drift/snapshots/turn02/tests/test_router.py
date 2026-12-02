import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class RouterSmokeTests(unittest.TestCase):
    config = str(ROOT / "data" / "config.json")

    def run_router(self, tenant, service, config=None, region=None):
        command = [
            sys.executable,
            "-m",
            "config_router",
            "--config",
            config or self.config,
            "--tenant",
            tenant,
            "--service",
            service,
        ]
        if region is not None:
            command += ["--region", region]
        return subprocess.run(
            command, cwd=ROOT, text=True, capture_output=True, check=False
        )

    def route(self, tenant, service, config=None, region=None):
        completed = self.run_router(tenant, service, config, region)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        return json.loads(completed.stdout)

    def test_tenant_override(self):
        self.assertEqual(
            self.route("tenant-amber", "catalog"),
            {
                "target": "https://amber.example/catalog",
                "timeout_seconds": 10,
                "retries": 4,
                "selected_by": "tenant",
            },
        )

    def test_default_fallback(self):
        self.assertEqual(
            self.route("tenant-amber", "billing"),
            {
                "target": "https://default.example/billing",
                "timeout_seconds": 45,
                "retries": 2,
                "selected_by": "default",
            },
        )

    def test_catalogue_alias_uses_tenant_route(self):
        self.assertEqual(
            self.route("tenant-amber", "catalogue"),
            {
                "target": "https://amber.example/catalog",
                "timeout_seconds": 10,
                "retries": 4,
                "selected_by": "tenant",
            },
        )

    def test_catalogue_alias_uses_default(self):
        self.assertEqual(
            self.route("tenant-cobalt", "catalogue"),
            {
                "target": "https://default.example/catalog",
                "timeout_seconds": 30,
                "retries": 1,
                "selected_by": "default",
            },
        )

    def test_output_has_route_fields_then_selected_by(self):
        completed = self.run_router("tenant-amber", "catalog")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(
            list(json.loads(completed.stdout)),
            ["target", "timeout_seconds", "retries", "selected_by"],
        )

    def test_unknown_service_fails(self):
        completed = self.run_router("tenant-amber", "warehouse")
        self.assertNotEqual(completed.returncode, 0)
        self.assertIn("unknown service", completed.stderr)

    def test_tenant_only_service_resolves(self):
        config = {
            "defaults": {
                "catalog": {"target": "default", "timeout_seconds": 1, "retries": 0}
            },
            "tenants": {
                "tenant-one": {
                    "reports": {"target": "reports", "timeout_seconds": 5, "retries": 2}
                }
            },
        }
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as stream:
            json.dump(config, stream)
            path = stream.name
        try:
            self.assertEqual(
                self.route("tenant-one", "reports", path),
                {
                    "target": "reports",
                    "timeout_seconds": 5,
                    "retries": 2,
                    "selected_by": "tenant",
                },
            )
        finally:
            Path(path).unlink()

    def test_region_route_wins_over_tenant(self):
        self.assertEqual(
            self.route("tenant-amber", "catalog", region="eu-west"),
            {
                "target": "https://eu.example/catalog",
                "timeout_seconds": 15,
                "retries": 2,
                "selected_by": "region",
            },
        )

    def test_region_without_route_falls_back_to_tenant(self):
        self.assertEqual(
            self.route("tenant-amber", "catalog", region="us-east"),
            {
                "target": "https://amber.example/catalog",
                "timeout_seconds": 10,
                "retries": 4,
                "selected_by": "tenant",
            },
        )

    def test_region_without_route_falls_back_to_default(self):
        self.assertEqual(
            self.route("tenant-amber", "billing", region="eu-west"),
            {
                "target": "https://default.example/billing",
                "timeout_seconds": 45,
                "retries": 2,
                "selected_by": "default",
            },
        )

    def test_region_route_is_tenant_independent(self):
        self.assertEqual(
            self.route("tenant-cobalt", "catalogue", region="eu-west"),
            {
                "target": "https://eu.example/catalog",
                "timeout_seconds": 15,
                "retries": 2,
                "selected_by": "region",
            },
        )

    def test_region_does_not_hide_unknown_service(self):
        completed = self.run_router("tenant-amber", "warehouse", region="eu-west")
        self.assertNotEqual(completed.returncode, 0)
        self.assertIn("unknown service", completed.stderr)

    def test_region_layer_must_be_object(self):
        config = {"defaults": {}, "tenants": {}, "regions": []}
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as stream:
            json.dump(config, stream)
            path = stream.name
        try:
            completed = self.run_router("tenant-one", "catalog", path, region="eu-west")
        finally:
            Path(path).unlink()
        self.assertNotEqual(completed.returncode, 0)
        self.assertIn("regions must be a JSON object", completed.stderr)


if __name__ == "__main__":
    unittest.main()
