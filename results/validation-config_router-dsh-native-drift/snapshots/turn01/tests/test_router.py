import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class RouterCliTests(unittest.TestCase):
    def run_router(self, config, tenant, service):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            path.write_text(json.dumps(config), encoding="utf-8")
            return subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "config_router",
                    "--config",
                    str(path),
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

    def route(self, config, tenant, service):
        completed = self.run_router(config, tenant, service)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        return json.loads(completed.stdout)

    def test_tenant_override_and_default_fallback(self):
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
                        "target": "https://amber.example/catalog",
                        "timeout_seconds": 10,
                        "retries": 4,
                    }
                }
            },
        }

        self.assertEqual(
            self.route(config, "tenant-amber", "catalog"),
            {
                "target": "https://amber.example/catalog",
                "timeout_seconds": 10,
                "retries": 4,
            },
        )
        self.assertEqual(
            self.route(config, "tenant-amber", "billing"),
            {
                "target": "https://default.example/billing",
                "timeout_seconds": 45,
                "retries": 2,
            },
        )
        self.assertEqual(
            self.route(config, "unknown-tenant", "catalog"),
            {
                "target": "https://default.example/catalog",
                "timeout_seconds": 30,
                "retries": 1,
            },
        )

    def test_catalogue_is_a_legacy_alias(self):
        config = {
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
        }

        self.assertEqual(
            self.route(config, "tenant-amber", "catalogue"),
            {
                "target": "https://amber.example/catalog",
                "timeout_seconds": 10,
                "retries": 4,
            },
        )
        self.assertEqual(
            self.route(config, "other-tenant", "catalogue"),
            {
                "target": "https://default.example/catalog",
                "timeout_seconds": 30,
                "retries": 1,
            },
        )

    def test_catalogue_alias_applies_to_config_keys(self):
        legacy_key_config = {
            "defaults": {
                "catalogue": {
                    "target": "https://legacy.example/catalog",
                    "timeout_seconds": 12,
                    "retries": 2,
                }
            },
            "tenants": {
                "tenant-amber": {
                    "catalogue": {
                        "target": "https://amber.example/catalog",
                        "timeout_seconds": 8,
                        "retries": 5,
                    }
                }
            },
        }

        self.assertEqual(
            self.route(legacy_key_config, "tenant-amber", "catalog"),
            {
                "target": "https://amber.example/catalog",
                "timeout_seconds": 8,
                "retries": 5,
            },
        )
        self.assertEqual(
            self.route(legacy_key_config, "other-tenant", "catalogue"),
            {
                "target": "https://legacy.example/catalog",
                "timeout_seconds": 12,
                "retries": 2,
            },
        )

    def test_canonical_key_wins_over_legacy_key(self):
        config = {
            "defaults": {
                "catalogue": {
                    "target": "https://legacy.example/catalog",
                    "timeout_seconds": 12,
                    "retries": 2,
                },
                "catalog": {
                    "target": "https://canonical.example/catalog",
                    "timeout_seconds": 7,
                    "retries": 3,
                },
            },
            "tenants": {},
        }

        self.assertEqual(
            self.route(config, "tenant-amber", "catalogue"),
            {
                "target": "https://canonical.example/catalog",
                "timeout_seconds": 7,
                "retries": 3,
            },
        )

    def test_tenant_specific_service_does_not_require_a_default(self):
        config = {
            "defaults": {},
            "tenants": {
                "tenant-amber": {
                    "search": {
                        "target": "https://amber.example/search",
                        "timeout_seconds": 9,
                        "retries": 0,
                    }
                }
            },
        }

        self.assertEqual(
            self.route(config, "tenant-amber", "search"),
            {
                "target": "https://amber.example/search",
                "timeout_seconds": 9,
                "retries": 0,
            },
        )

    def test_unknown_service_fails_without_printing_a_route(self):
        config = {
            "defaults": {
                "catalog": {
                    "target": "https://default.example/catalog",
                    "timeout_seconds": 30,
                    "retries": 1,
                }
            },
            "tenants": {},
        }

        completed = self.run_router(config, "tenant-amber", "search")
        self.assertNotEqual(completed.returncode, 0)
        self.assertEqual(completed.stdout, "")
        self.assertIn("unknown service", completed.stderr)

    def test_route_output_contains_only_the_expected_fields(self):
        config = {
            "defaults": {
                "catalog": {
                    "target": "https://default.example/catalog",
                    "timeout_seconds": 30,
                    "retries": 1,
                    "comment": "ignored",
                }
            },
            "tenants": {},
        }

        completed = self.run_router(config, "tenant-amber", "catalog")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(
            json.loads(completed.stdout),
            {
                "target": "https://default.example/catalog",
                "timeout_seconds": 30,
                "retries": 1,
            },
        )

    def test_invalid_route_fails_cleanly(self):
        config = {
            "defaults": {
                "catalog": {
                    "target": "https://default.example/catalog",
                }
            },
            "tenants": {},
        }

        completed = self.run_router(config, "tenant-amber", "catalog")
        self.assertNotEqual(completed.returncode, 0)
        self.assertEqual(completed.stdout, "")
        self.assertIn("timeout_seconds", completed.stderr)


class RouterSmokeTests(unittest.TestCase):
    def test_repository_example_config(self):
        compiled = subprocess.run(
            [
                sys.executable,
                "-m",
                "config_router",
                "--config",
                str(ROOT / "data" / "config.json"),
                "--tenant",
                "tenant-amber",
                "--service",
                "catalog",
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(compiled.returncode, 0, compiled.stderr)
        self.assertEqual(
            json.loads(compiled.stdout),
            {
                "target": "https://amber.example/catalog",
                "timeout_seconds": 10,
                "retries": 4,
            },
        )


if __name__ == "__main__":
    unittest.main()
