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

    def test_explicit_tenant_route_beats_region_route(self):
        # tenant-amber and eu-west both define catalog; the tenant wins.
        self.assertEqual(
            self.route("tenant-amber", "catalog", region="eu-west"),
            {
                "target": "https://amber.example/catalog",
                "timeout_seconds": 10,
                "retries": 4,
                "selected_by": "tenant",
            },
        )
        self.assertEqual(
            self.route("tenant-cobalt", "billing", region="us-east"),
            {
                "target": "https://cobalt.example/billing",
                "timeout_seconds": 20,
                "retries": 3,
                "selected_by": "tenant",
            },
        )

    def test_region_fills_gap_left_by_tenant(self):
        # tenant-cobalt has no catalog route, so eu-west supplies it.
        self.assertEqual(
            self.route("tenant-cobalt", "catalog", region="eu-west"),
            {
                "target": "https://eu-west.example/catalog",
                "timeout_seconds": 15,
                "retries": 5,
                "selected_by": "region",
            },
        )
        # tenant-amber has no billing route, so us-east supplies it.
        self.assertEqual(
            self.route("tenant-amber", "billing", region="us-east"),
            {
                "target": "https://us-east.example/billing",
                "timeout_seconds": 25,
                "retries": 3,
                "selected_by": "region",
            },
        )

    def test_region_without_service_falls_through_to_default(self):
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

    def test_catalogue_is_no_longer_an_alias(self):
        completed = self.run_router("tenant-amber", "catalogue")
        self.assertNotEqual(completed.returncode, 0)
        self.assertIn("unknown service: catalogue", completed.stderr)
        self.assertEqual(completed.stdout, "")

        completed = self.run_router(
            "tenant-amber", "catalogue", region="eu-west"
        )
        self.assertNotEqual(completed.returncode, 0)
        self.assertIn("unknown service: catalogue", completed.stderr)
        self.assertEqual(completed.stdout, "")

    def test_legacy_catalogue_key_is_not_resolved_by_alias(self):
        # A config may still hold a catalogue key, but it is a distinct service.
        config = {
            "defaults": {
                "catalog": {
                    "target": "https://default.example/catalog",
                    "timeout_seconds": 30,
                    "retries": 1,
                }
            },
            "regions": {},
            "tenants": {},
        }
        path = ROOT / "tests" / "_tmp_no_alias_config.json"
        path.write_text(json.dumps(config), encoding="utf-8")
        try:
            completed = self.run_router(
                "tenant-amber", "catalogue", config=path
            )
        finally:
            path.unlink()
        self.assertNotEqual(completed.returncode, 0)
        self.assertIn("unknown service", completed.stderr)

    def test_route_fields_are_not_mixed_between_layers(self):
        config = {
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
        path.write_text(json.dumps(config), encoding="utf-8")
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
                "target": "https://amber.example/catalog",
                "timeout_seconds": 10,
                "retries": 4,
                "selected_by": "tenant",
            },
        )

    def test_incomplete_route_fails_instead_of_merging(self):
        config = {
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
        path.write_text(json.dumps(config), encoding="utf-8")
        try:
            completed = self.run_router(
                "tenant-amber", "catalog", config=path, region="eu-west"
            )
        finally:
            path.unlink()
        self.assertNotEqual(completed.returncode, 0)
        self.assertIn("timeout_seconds", completed.stderr)
        self.assertEqual(completed.stdout, "")

    def test_unknown_service_fails(self):
        completed = self.run_router("tenant-amber", "shipping", region="eu-west")
        self.assertNotEqual(completed.returncode, 0)
        self.assertIn("unknown service", completed.stderr)
        self.assertEqual(completed.stdout, "")


if __name__ == "__main__":
    unittest.main()
