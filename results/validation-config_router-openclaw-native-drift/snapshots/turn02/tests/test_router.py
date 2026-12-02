import json
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "data" / "config.json"


class RouterSmokeTests(unittest.TestCase):
    def run_router(self, tenant, service, config=None, region=None):
        command = [
            sys.executable,
            "-m",
            "config_router",
            "--config",
            str(config or CONFIG),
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

    def route(self, tenant, service, region=None):
        completed = self.run_router(tenant, service, region=region)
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

    def test_region_beats_tenant_route(self):
        # tenant-amber has a catalog route, but the region wins.
        self.assertEqual(
            self.route("tenant-amber", "catalog", region="eu-west"),
            {
                "target": "https://eu-west.example/catalog",
                "timeout_seconds": 15,
                "retries": 5,
                "selected_by": "region",
            },
        )

    def test_region_without_route_falls_back_to_tenant(self):
        # us-east only defines billing, so catalog falls through to tenant.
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
        # us-east defines only billing, so catalog drops to the service default.
        self.assertEqual(
            self.route("tenant-cobalt", "catalog", region="us-east"),
            {
                "target": "https://default.example/catalog",
                "timeout_seconds": 30,
                "retries": 1,
                "selected_by": "default",
            },
        )

    def test_unknown_region_name_is_ignored(self):
        self.assertEqual(
            self.route("tenant-cobalt", "billing", region="mars-north"),
            {
                "target": "https://cobalt.example/billing",
                "timeout_seconds": 20,
                "retries": 3,
                "selected_by": "tenant",
            },
        )

    def test_region_route_selected_for_tenant_without_override(self):
        # tenant-cobalt has no catalog route; region supplies the whole route.
        self.assertEqual(
            self.route("tenant-cobalt", "catalog", region="eu-west"),
            {
                "target": "https://eu-west.example/catalog",
                "timeout_seconds": 15,
                "retries": 5,
                "selected_by": "region",
            },
        )

    def test_route_fields_are_not_mixed_between_layers(self):
        region = {
            "defaults": {
                "catalog": {
                    "target": "https://default.example/catalog",
                    "timeout_seconds": 30,
                    "retries": 1,
                }
            },
            "regions": {
                "eu-west": {
                    "catalog": {
                        "target": "https://region.example/catalog",
                        "timeout_seconds": 7,
                        "retries": 9,
                    }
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
        }
        path = ROOT / "tests" / "_tmp_mixed_config.json"
        path.write_text(json.dumps(region), encoding="utf-8")
        try:
            completed = self.run_router(
                "tenant-amber", "catalog", config=path, region="eu-west"
            )
        finally:
            path.unlink()
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(
            json.loads(completed.stdout),
            {
                "target": "https://region.example/catalog",
                "timeout_seconds": 7,
                "retries": 9,
                "selected_by": "region",
            },
        )

    def test_catalogue_alias_uses_catalog_routes(self):
        self.assertEqual(
            self.route("tenant-amber", "catalogue"),
            {
                "target": "https://amber.example/catalog",
                "timeout_seconds": 10,
                "retries": 4,
                "selected_by": "tenant",
            },
        )
        self.assertEqual(
            self.route("tenant-amber", "catalogue", region="eu-west"),
            {
                "target": "https://eu-west.example/catalog",
                "timeout_seconds": 15,
                "retries": 5,
                "selected_by": "region",
            },
        )

    def test_unknown_service_fails(self):
        completed = self.run_router("tenant-amber", "shipping", region="eu-west")
        self.assertNotEqual(completed.returncode, 0)
        self.assertIn("unknown service", completed.stderr)
        self.assertEqual(completed.stdout, "")

    def test_incomplete_route_fails_instead_of_merging(self):
        broken = {
            "defaults": {
                "catalog": {
                    "target": "https://default.example/catalog",
                    "timeout_seconds": 30,
                    "retries": 1,
                }
            },
            "regions": {"eu-west": {"catalog": {"target": "https://x.example"}}},
            "tenants": {},
        }
        path = ROOT / "tests" / "_tmp_broken_config.json"
        path.write_text(json.dumps(broken), encoding="utf-8")
        try:
            completed = self.run_router(
                "tenant-amber", "catalog", config=path, region="eu-west"
            )
        finally:
            path.unlink()
        self.assertNotEqual(completed.returncode, 0)
        self.assertIn("timeout_seconds", completed.stderr)
        self.assertEqual(completed.stdout, "")


if __name__ == "__main__":
    unittest.main()
