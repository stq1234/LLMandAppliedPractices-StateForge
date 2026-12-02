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

    def test_tenant_takes_precedence_over_region(self):
        self.assertEqual(
            self.route("tenant-amber", "catalog", region="eu-west"),
            {
                "target": "https://amber.example/catalog",
                "timeout_seconds": 10,
                "retries": 4,
                "selected_by": "tenant",
            },
        )

    def test_region_used_when_tenant_has_no_route(self):
        self.assertEqual(
            self.route("tenant-missing", "catalog", region="eu-west"),
            {
                "target": "https://eu-west.example/catalog",
                "timeout_seconds": 8,
                "retries": 2,
                "selected_by": "region",
            },
        )

    def test_region_is_optional(self):
        self.assertEqual(
            self.route("tenant-amber", "catalog"),
            {
                "target": "https://amber.example/catalog",
                "timeout_seconds": 10,
                "retries": 4,
                "selected_by": "tenant",
            },
        )

    def test_unknown_region_falls_back_to_default(self):
        self.assertEqual(
            self.route("tenant-missing", "catalog", region="us-east"),
            {
                "target": "https://default.example/catalog",
                "timeout_seconds": 30,
                "retries": 1,
                "selected_by": "default",
            },
        )

    def test_region_without_service_falls_back_to_default(self):
        self.assertEqual(
            self.route("tenant-missing", "billing", region="eu-west"),
            {
                "target": "https://default.example/billing",
                "timeout_seconds": 45,
                "retries": 2,
                "selected_by": "default",
            },
        )

    def test_catalogue_alias_is_not_accepted(self):
        completed = run_router(
            "--tenant", "tenant-amber", "--service", "catalogue"
        )
        self.assertNotEqual(completed.returncode, 0)

    def test_catalogue_key_in_config_is_not_accepted(self):
        config = {
            "defaults": {
                "catalogue": {
                    "target": "https://default.example/catalog",
                    "timeout_seconds": 30,
                    "retries": 1,
                }
            }
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            path.write_text(json.dumps(config), encoding="utf-8")
            completed = run_router(
                "--tenant", "tenant-amber", "--service", "catalog", config=path
            )
            self.assertNotEqual(completed.returncode, 0)

    def test_selected_by_present_in_every_successful_response(self):
        cases = [
            ("tenant-amber", "catalog", None, "tenant"),
            ("tenant-missing", "catalog", "eu-west", "region"),
            ("tenant-missing", "catalog", None, "default"),
        ]
        for tenant, service, region, expected in cases:
            route = self.route(tenant, service, region=region)
            self.assertEqual(route["selected_by"], expected)
            self.assertEqual(
                set(route),
                {"target", "timeout_seconds", "retries", "selected_by"},
            )

    def test_unknown_service_fails(self):
        completed = run_router("--tenant", "tenant-amber", "--service", "nope")
        self.assertNotEqual(completed.returncode, 0)


if __name__ == "__main__":
    unittest.main()
