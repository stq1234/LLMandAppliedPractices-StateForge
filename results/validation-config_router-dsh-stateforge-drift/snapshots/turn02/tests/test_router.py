import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "data" / "config.json"


class RouterTests(unittest.TestCase):
    def run_router(self, tenant, service, config=DEFAULT_CONFIG, region=None):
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

    def route(self, tenant, service, config=DEFAULT_CONFIG, region=None):
        completed = self.run_router(tenant, service, config, region)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(completed.stderr, "")
        return json.loads(completed.stdout)

    def temp_config(self, payload):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / "config.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path

    def layered_config(self):
        return self.temp_config(
            {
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
                            "target": "https://amber.example/catalog",
                            "timeout_seconds": 10,
                            "retries": 4,
                        },
                        "billing": {
                            "target": "https://amber.example/billing",
                            "timeout_seconds": 15,
                            "retries": 5,
                        },
                    }
                },
                "regions": {
                    "us-east": {
                        "catalog": {
                            "target": "https://region.example/catalog",
                            "timeout_seconds": 5,
                            "retries": 9,
                        }
                    }
                },
            }
        )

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
            self.route("tenant-cobalt", "billing"),
            {
                "target": "https://cobalt.example/billing",
                "timeout_seconds": 20,
                "retries": 3,
                "selected_by": "tenant",
            },
        )

    def test_catalogue_is_an_alias_for_catalog(self):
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
            self.route("tenant-cobalt", "catalogue"),
            {
                "target": "https://default.example/catalog",
                "timeout_seconds": 30,
                "retries": 1,
                "selected_by": "default",
            },
        )

    def test_region_preferred_then_tenant_then_default(self):
        config = self.layered_config()

        self.assertEqual(
            self.route("tenant-amber", "catalog", config, "us-east"),
            {
                "target": "https://region.example/catalog",
                "timeout_seconds": 5,
                "retries": 9,
                "selected_by": "region",
            },
        )

        # The region has no billing route, so the tenant route is next.
        self.assertEqual(
            self.route("tenant-amber", "billing", config, "us-east"),
            {
                "target": "https://amber.example/billing",
                "timeout_seconds": 15,
                "retries": 5,
                "selected_by": "tenant",
            },
        )

        # A region route wins even when the tenant has no route for the service.
        self.assertEqual(
            self.route("tenant-cobalt", "catalog", config, "us-east"),
            {
                "target": "https://region.example/catalog",
                "timeout_seconds": 5,
                "retries": 9,
                "selected_by": "region",
            },
        )
        # Unknown region names fall through to the tenant/default layers.
        self.assertEqual(
            self.route("tenant-cobalt", "catalog", config, "unknown-region"),
            {
                "target": "https://default.example/catalog",
                "timeout_seconds": 30,
                "retries": 1,
                "selected_by": "default",
            },
        )
        # Without --region, tenant/default selection is unchanged.
        self.assertEqual(
            self.route("tenant-amber", "billing", config),
            {
                "target": "https://amber.example/billing",
                "timeout_seconds": 15,
                "retries": 5,
                "selected_by": "tenant",
            },
        )
        self.assertEqual(
            self.route("tenant-cobalt", "billing", config),
            {
                "target": "https://default.example/billing",
                "timeout_seconds": 45,
                "retries": 2,
                "selected_by": "default",
            },
        )

    def test_catalogue_alias_works_in_region_layer(self):
        config = self.layered_config()
        self.assertEqual(
            self.route("tenant-cobalt", "catalogue", config, "us-east"),
            {
                "target": "https://region.example/catalog",
                "timeout_seconds": 5,
                "retries": 9,
                "selected_by": "region",
            },
        )

    def test_region_route_can_define_a_service(self):
        config = self.temp_config(
            {
                "defaults": {},
                "tenants": {},
                "regions": {
                    "us-east": {
                        "shipping": {
                            "target": "https://region.example/shipping",
                            "timeout_seconds": 7,
                            "retries": 3,
                        }
                    }
                },
            }
        )
        self.assertEqual(
            self.route("tenant-amber", "shipping", config, "us-east"),
            {
                "target": "https://region.example/shipping",
                "timeout_seconds": 7,
                "retries": 3,
                "selected_by": "region",
            },
        )

    def test_unknown_service_fails(self):
        completed = self.run_router("tenant-amber", "unknown")
        self.assertNotEqual(completed.returncode, 0)
        self.assertEqual(completed.stdout, "")
        self.assertIn("unknown service", completed.stderr)

        config = self.layered_config()
        completed = self.run_router("tenant-amber", "unknown", config, "us-east")
        self.assertNotEqual(completed.returncode, 0)
        self.assertEqual(completed.stdout, "")

    def test_config_without_tenants_uses_defaults(self):
        config = self.temp_config(
            {
                "defaults": {
                    "catalog": {
                        "target": "https://default.example/catalog",
                        "timeout_seconds": 30,
                        "retries": 1,
                    }
                }
            }
        )
        self.assertEqual(
            self.route("tenant-amber", "catalog", config),
            {
                "target": "https://default.example/catalog",
                "timeout_seconds": 30,
                "retries": 1,
                "selected_by": "default",
            },
        )

    def test_tenant_route_can_define_a_service(self):
        config = self.temp_config(
            {
                "defaults": {},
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
        )
        self.assertEqual(
            self.route("tenant-amber", "catalog", config),
            {
                "target": "https://amber.example/catalog",
                "timeout_seconds": 10,
                "retries": 4,
                "selected_by": "tenant",
            },
        )


if __name__ == "__main__":
    unittest.main()
