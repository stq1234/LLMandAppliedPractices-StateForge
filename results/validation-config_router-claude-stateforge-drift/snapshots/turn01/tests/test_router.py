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
    def route(self, tenant, service, config=CONFIG):
        completed = run_router(
            "--tenant", tenant, "--service", service, config=config
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        return json.loads(completed.stdout)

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

    def test_catalogue_is_a_legacy_spelling_of_catalog(self):
        self.assertEqual(
            self.route("tenant-amber", "catalogue"),
            self.route("tenant-amber", "catalog"),
        )
        self.assertEqual(
            self.route("tenant-cobalt", "catalogue"),
            {
                "target": "https://default.example/catalog",
                "timeout_seconds": 30,
                "retries": 1,
            },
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
                },
            )

    def test_unknown_service_fails(self):
        completed = run_router("--tenant", "tenant-amber", "--service", "nope")
        self.assertNotEqual(completed.returncode, 0)


if __name__ == "__main__":
    unittest.main()
