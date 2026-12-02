import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "data" / "config.json"


class RouterTests(unittest.TestCase):
    def run_router(self, tenant, service, config=DEFAULT_CONFIG):
        return subprocess.run(
            [
                sys.executable,
                "-m",
                "config_router",
                "--config",
                str(config),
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

    def route(self, tenant, service, config=DEFAULT_CONFIG):
        completed = self.run_router(tenant, service, config)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(completed.stderr, "")
        return json.loads(completed.stdout)

    def temp_config(self, payload):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / "config.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path

    def test_tenant_override_and_default_fallback(self):
        self.assertEqual(
            self.route("tenant-amber", "catalog"),
            {
                "target": "https://amber.example/catalog",
                "timeout_seconds": 10,
                "retries": 4,
            },
        )
        self.assertEqual(
            self.route("tenant-amber", "billing"),
            {
                "target": "https://default.example/billing",
                "timeout_seconds": 45,
                "retries": 2,
            },
        )
        self.assertEqual(
            self.route("tenant-cobalt", "billing"),
            {
                "target": "https://cobalt.example/billing",
                "timeout_seconds": 20,
                "retries": 3,
            },
        )

    def test_catalogue_is_an_alias_for_catalog(self):
        self.assertEqual(
            self.route("tenant-amber", "catalogue"),
            {
                "target": "https://amber.example/catalog",
                "timeout_seconds": 10,
                "retries": 4,
            },
        )
        self.assertEqual(
            self.route("tenant-cobalt", "catalogue"),
            {
                "target": "https://default.example/catalog",
                "timeout_seconds": 30,
                "retries": 1,
            },
        )

    def test_unknown_service_fails(self):
        completed = self.run_router("tenant-amber", "unknown")
        self.assertNotEqual(completed.returncode, 0)
        self.assertEqual(completed.stdout, "")
        self.assertIn("unknown service", completed.stderr)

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
            },
        )


if __name__ == "__main__":
    unittest.main()
