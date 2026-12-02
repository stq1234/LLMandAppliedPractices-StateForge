import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class RouterSmokeTests(unittest.TestCase):
    config = str(ROOT / "data" / "config.json")

    def run_router(self, tenant, service, config=None):
        return subprocess.run(
            [
                sys.executable,
                "-m",
                "config_router",
                "--config",
                config or self.config,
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

    def route(self, tenant, service, config=None):
        completed = self.run_router(tenant, service, config)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        return json.loads(completed.stdout)

    def test_tenant_override(self):
        self.assertEqual(
            self.route("tenant-amber", "catalog"),
            {
                "target": "https://amber.example/catalog",
                "timeout_seconds": 10,
                "retries": 4,
            },
        )

    def test_default_fallback(self):
        self.assertEqual(
            self.route("tenant-amber", "billing"),
            {
                "target": "https://default.example/billing",
                "timeout_seconds": 45,
                "retries": 2,
            },
        )

    def test_catalogue_alias_uses_tenant_route(self):
        self.assertEqual(
            self.route("tenant-amber", "catalogue"),
            {
                "target": "https://amber.example/catalog",
                "timeout_seconds": 10,
                "retries": 4,
            },
        )

    def test_catalogue_alias_uses_default(self):
        self.assertEqual(
            self.route("tenant-cobalt", "catalogue"),
            {
                "target": "https://default.example/catalog",
                "timeout_seconds": 30,
                "retries": 1,
            },
        )

    def test_output_has_only_route_fields(self):
        completed = self.run_router("tenant-amber", "catalog")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(
            list(json.loads(completed.stdout)),
            ["target", "timeout_seconds", "retries"],
        )

    def test_unknown_service_fails(self):
        completed = self.run_router("tenant-amber", "warehouse")
        self.assertNotEqual(completed.returncode, 0)
        self.assertIn("unknown service", completed.stderr)

    def test_tenant_only_service_resolves(self):
        config = {
            "defaults": {"catalog": {"target": "default", "timeout_seconds": 1, "retries": 0}},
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
                {"target": "reports", "timeout_seconds": 5, "retries": 2},
            )
        finally:
            Path(path).unlink()


if __name__ == "__main__":
    unittest.main()
