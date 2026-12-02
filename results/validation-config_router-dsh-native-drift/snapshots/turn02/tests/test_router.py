import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def expected_route(target, timeout_seconds, retries, selected_by):
    return {
        "target": target,
        "timeout_seconds": timeout_seconds,
        "retries": retries,
        "selected_by": selected_by,
    }


class RouterCliTests(unittest.TestCase):
    def run_router(self, config, tenant, service, region=None):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            path.write_text(json.dumps(config), encoding="utf-8")
            command = [
                sys.executable,
                "-m",
                "config_router",
                "--config",
                str(path),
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

    def route(self, config, tenant, service, region=None):
        completed = self.run_router(config, tenant, service, region)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        return json.loads(completed.stdout)

    def test_region_precedes_tenant_which_precedes_default(self):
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
                        "timeout_seconds": 10,
                        "retries": 4,
                    },
                    "billing": {
                        "target": "https://tenant.example/billing",
                        "timeout_seconds": 11,
                        "retries": 5,
                    },
                }
            },
            "regions": {
                "eu-west": {
                    "catalog": {
                        "target": "https://region.example/catalog",
                        "timeout_seconds": 5,
                        "retries": 9,
                    }
                },
                "us-east": {
                    "billing": {
                        "target": "https://region.example/billing",
                        "timeout_seconds": 6,
                        "retries": 8,
                    }
                },
            },
        }

        self.assertEqual(
            self.route(config, "tenant-amber", "catalog", region="eu-west"),
            expected_route(
                "https://region.example/catalog", 5, 9, "region"
            ),
        )
        self.assertEqual(
            self.route(config, "tenant-amber", "catalog", region="us-east"),
            expected_route(
                "https://tenant.example/catalog", 10, 4, "tenant"
            ),
        )
        self.assertEqual(
            self.route(config, "tenant-amber", "catalog", region="ap-south"),
            expected_route(
                "https://tenant.example/catalog", 10, 4, "tenant"
            ),
        )
        self.assertEqual(
            self.route(config, "tenant-amber", "catalog"),
            expected_route(
                "https://tenant.example/catalog", 10, 4, "tenant"
            ),
        )
        self.assertEqual(
            self.route(config, "tenant-amber", "billing", region="us-east"),
            expected_route(
                "https://region.example/billing", 6, 8, "region"
            ),
        )
        self.assertEqual(
            self.route(config, "tenant-amber", "billing", region="eu-west"),
            expected_route(
                "https://tenant.example/billing", 11, 5, "tenant"
            ),
        )
        self.assertEqual(
            self.route(config, "unknown-tenant", "billing", region="eu-west"),
            expected_route(
                "https://default.example/billing", 45, 2, "default"
            ),
        )
        self.assertEqual(
            self.route(config, "unknown-tenant", "catalog", region="eu-west"),
            expected_route(
                "https://region.example/catalog", 5, 9, "region"
            ),
        )

    def test_catalogue_alias_in_arguments_and_config_keys(self):
        config = {
            "defaults": {
                "catalogue": {
                    "target": "https://default.example/catalog",
                    "timeout_seconds": 30,
                    "retries": 1,
                }
            },
            "tenants": {
                "tenant-amber": {
                    "catalogue": {
                        "target": "https://tenant.example/catalog",
                        "timeout_seconds": 10,
                        "retries": 4,
                    }
                }
            },
            "regions": {
                "eu-west": {
                    "catalogue": {
                        "target": "https://region.example/catalog",
                        "timeout_seconds": 5,
                        "retries": 9,
                    }
                }
            },
        }

        self.assertEqual(
            self.route(config, "tenant-amber", "catalog", region="eu-west"),
            expected_route(
                "https://region.example/catalog", 5, 9, "region"
            ),
        )
        self.assertEqual(
            self.route(
                config, "tenant-amber", "catalogue", region="eu-west"
            ),
            expected_route(
                "https://region.example/catalog", 5, 9, "region"
            ),
        )
        self.assertEqual(
            self.route(config, "tenant-amber", "catalogue", region="us-east"),
            expected_route(
                "https://tenant.example/catalog", 10, 4, "tenant"
            ),
        )
        self.assertEqual(
            self.route(config, "other-tenant", "catalogue"),
            expected_route(
                "https://default.example/catalog", 30, 1, "default"
            ),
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
            expected_route(
                "https://canonical.example/catalog", 7, 3, "default"
            ),
        )

    def test_region_specific_service_does_not_require_other_layers(self):
        config = {
            "defaults": {},
            "tenants": {},
            "regions": {
                "eu-west": {
                    "search": {
                        "target": "https://region.example/search",
                        "timeout_seconds": 9,
                        "retries": 0,
                    }
                }
            },
        }

        self.assertEqual(
            self.route(config, "tenant-amber", "search", region="eu-west"),
            expected_route(
                "https://region.example/search", 9, 0, "region"
            ),
        )
        self.assertNotEqual(
            self.run_router(
                config, "tenant-amber", "search", region="us-east"
            ).returncode,
            0,
        )
        self.assertNotEqual(
            self.run_router(config, "tenant-amber", "search").returncode, 0
        )

    def test_tenant_specific_service_does_not_require_a_default(self):
        config = {
            "defaults": {},
            "tenants": {
                "tenant-amber": {
                    "search": {
                        "target": "https://tenant.example/search",
                        "timeout_seconds": 9,
                        "retries": 0,
                    }
                }
            },
        }

        self.assertEqual(
            self.route(config, "tenant-amber", "search"),
            expected_route(
                "https://tenant.example/search", 9, 0, "tenant"
            ),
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
            "regions": {"eu-west": {}},
        }

        completed = self.run_router(
            config, "tenant-amber", "ghost", region="eu-west"
        )
        self.assertNotEqual(completed.returncode, 0)
        self.assertEqual(completed.stdout, "")
        self.assertIn("unknown service", completed.stderr)

    def test_output_contains_only_route_fields_and_selected_by(self):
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
        payload = json.loads(completed.stdout)
        self.assertEqual(
            payload,
            expected_route(
                "https://default.example/catalog", 30, 1, "default"
            ),
        )
        self.assertEqual(
            set(payload),
            {"target", "timeout_seconds", "retries", "selected_by"},
        )

    def test_incomplete_region_route_is_not_filled_from_tenant(self):
        config = {
            "defaults": {},
            "tenants": {
                "tenant-amber": {
                    "catalog": {
                        "target": "https://tenant.example/catalog",
                        "timeout_seconds": 10,
                        "retries": 4,
                    }
                }
            },
            "regions": {
                "eu-west": {
                    "catalog": {
                        "target": "https://region.example/catalog",
                    }
                }
            },
        }

        completed = self.run_router(
            config, "tenant-amber", "catalog", region="eu-west"
        )
        self.assertNotEqual(completed.returncode, 0)
        self.assertEqual(completed.stdout, "")
        self.assertIn("timeout_seconds", completed.stderr)

        self.assertEqual(
            self.route(config, "tenant-amber", "catalog", region="us-east"),
            expected_route(
                "https://tenant.example/catalog", 10, 4, "tenant"
            ),
        )


class RouterSmokeTests(unittest.TestCase):
    def test_repository_example_config(self):
        completed = subprocess.run(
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
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(
            json.loads(completed.stdout),
            expected_route(
                "https://amber.example/catalog", 10, 4, "tenant"
            ),
        )

    def test_region_option_is_optional(self):
        completed = subprocess.run(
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
                "--region",
                "eu-west",
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(
            json.loads(completed.stdout),
            expected_route(
                "https://amber.example/catalog", 10, 4, "tenant"
            ),
        )


if __name__ == "__main__":
    unittest.main()
