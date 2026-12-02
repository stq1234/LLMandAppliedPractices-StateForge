import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "data" / "config.json"


def run_router(*args, config=CONFIG):
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "config_router",
            "--config",
            str(config),
            *args,
        ],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )


class RouterSmokeTests(unittest.TestCase):
    def route(self, tenant, service, region=None, config=CONFIG):
        args = ["--tenant", tenant, "--service", service]
        if region is not None:
            args += ["--region", region]
        completed = run_router(*args, config=config)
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

    def test_region_takes_precedence_over_tenant(self):
        self.assertEqual(
            self.route("tenant-amber", "catalog", region="eu-west"),
            {
                "target": "https://eu-west.example/catalog",
                "timeout_seconds": 8,
                "retries": 2,
                "selected_by": "region",
            },
        )

    def test_unknown_region_falls_back_to_tenant(self):
        self.assertEqual(
            self.route("tenant-amber", "catalog", region="us-east"),
            {
                "target": "https://amber.example/catalog",
                "timeout_seconds": 10,
                "retries": 4,
                "selected_by": "tenant",
            },
        )

    def test_region_without_service_falls_back_to_tenant(self):
        self.assertEqual(
            self.route("tenant-amber", "billing", region="eu-west"),
            {
                "target": "https://default.example/billing",
                "timeout_seconds": 45,
                "retries": 2,
                "selected_by": "default",
            },
        )

    def test_catalogue_is_a_legacy_spelling_of_catalog(self):
        self.assertEqual(
            self.route("tenant-amber", "catalogue"),
            self.route("tenant-amber", "catalog"),
        )
        self.assertEqual(
            self.route("tenant-amber", "catalogue", region="eu-west"),
            self.route("tenant-amber", "catalog", region="eu-west"),
        )

    def test_legacy_spelling_inside_config_is_accepted(self):
        config = {
            "defaults": {
                "catalogue": {
                    "target": "https://default.example/catalog",
                    "timeout_seconds": 30,
                    "retries": 1,
                }
            },
            "regions": {
                "eu-west": {
                    "catalogue": {
                        "target": "https://region.example/catalog",
                        "timeout_seconds": 7,
                        "retries": 3,
                    }
                }
            },
            "tenants": {
                "tenant-legacy": {
                    "catalogue": {
                        "target": "https://legacy.example/catalog",
                        "timeout_seconds": 5,
                        "retries": 0,
                    }
                }
            },
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            path.write_text(json.dumps(config), encoding="utf-8")
            self.assertEqual(
                self.route("tenant-legacy", "catalog", config=path),
                {
                    "target": "https://legacy.example/catalog",
                    "timeout_seconds": 5,
                    "retries": 0,
                    "selected_by": "tenant",
                },
            )
            self.assertEqual(
                self.route("tenant-legacy", "catalog", "eu-west", config=path),
                {
                    "target": "https://region.example/catalog",
                    "timeout_seconds": 7,
                    "retries": 3,
                    "selected_by": "region",
                },
            )

    def test_route_fields_stay_together(self):
        route = self.route("tenant-amber", "catalog", region="eu-west")
        self.assertEqual(
            set(route), {"target", "timeout_seconds", "retries", "selected_by"}
        )

    def test_unknown_service_fails(self):
        completed = run_router("--tenant", "tenant-amber", "--service", "nope")
        self.assertNotEqual(completed.returncode, 0)


if __name__ == "__main__":
    unittest.main()
