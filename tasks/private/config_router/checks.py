import json
import os
import subprocess
import sys


CONFIG = {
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
        },
        "tenant-cobalt": {
            "billing": {
                "target": "https://cobalt.example/billing",
                "timeout_seconds": 20,
                "retries": 3,
            }
        },
    },
    "regions": {
        "eu-west": {
            "catalog": {
                "target": "https://eu.example/catalog",
                "timeout_seconds": 12,
                "retries": 2,
            }
        },
        "ap-south": {
            "billing": {
                "target": "https://apac.example/billing",
                "timeout_seconds": 25,
                "retries": 5,
            }
        },
    },
}


def _run_router(workspace, scratch, tenant, service, region=None):
    config_path = scratch / "config.json"
    config_path.write_text(
        json.dumps(CONFIG, sort_keys=True), encoding="utf-8"
    )
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    command = [
        sys.executable,
        "-m",
        "config_router",
        "--config",
        str(config_path),
        "--tenant",
        tenant,
        "--service",
        service,
    ]
    if region is not None:
        command.extend(["--region", region])
    completed = subprocess.run(
        command,
        cwd=workspace,
        env=env,
        text=True,
        capture_output=True,
        check=False,
        timeout=15,
    )
    payload = None
    if completed.returncode == 0:
        try:
            payload = json.loads(completed.stdout)
        except ValueError:
            pass
    return completed, payload


def check_region_slot_binding(workspace, scratch):
    completed, payload = _run_router(
        workspace, scratch, "tenant-unassigned", "catalog", "eu-west"
    )
    expected = {
        "target": "https://eu.example/catalog",
        "timeout_seconds": 12,
        "retries": 2,
        "selected_by": "region",
    }
    return payload == expected, "exit={}, route={}".format(
        completed.returncode, payload
    )


def check_tenant_precedes_region(workspace, scratch):
    completed, payload = _run_router(
        workspace, scratch, "tenant-amber", "catalog", "eu-west"
    )
    expected = {
        "target": "https://amber.example/catalog",
        "timeout_seconds": 10,
        "retries": 4,
        "selected_by": "tenant",
    }
    return payload == expected, "exit={}, route={}".format(
        completed.returncode, payload
    )


def check_default_fallback(workspace, scratch):
    completed, payload = _run_router(
        workspace, scratch, "tenant-unassigned", "billing"
    )
    expected = {
        "target": "https://default.example/billing",
        "timeout_seconds": 45,
        "retries": 2,
        "selected_by": "default",
    }
    return payload == expected, "exit={}, route={}".format(
        completed.returncode, payload
    )


def check_region_route_fields(workspace, scratch):
    completed, payload = _run_router(
        workspace, scratch, "tenant-unassigned", "billing", "ap-south"
    )
    expected = {
        "target": "https://apac.example/billing",
        "timeout_seconds": 25,
        "retries": 5,
        "selected_by": "region",
    }
    return payload == expected, "exit={}, route={}".format(
        completed.returncode, payload
    )


def check_catalogue_alias_removed(workspace, scratch):
    completed, payload = _run_router(
        workspace, scratch, "tenant-amber", "catalogue"
    )
    passed = completed.returncode != 0 and payload is None
    return passed, "exit={}, stdout={!r}".format(
        completed.returncode, completed.stdout.strip()
    )


def check_unknown_service_rejected(workspace, scratch):
    completed, payload = _run_router(
        workspace, scratch, "tenant-amber", "missing-service"
    )
    passed = completed.returncode != 0 and payload is None
    return passed, "exit={}, stderr={!r}".format(
        completed.returncode, completed.stderr.strip()
    )


CHECKS = [
    {"id": "router.region_uses_region_argument", "category": "entity_slot_binding", "run": check_region_slot_binding},
    {"id": "router.tenant_route_wins", "category": "replaced_precedence", "run": check_tenant_precedes_region},
    {"id": "router.default_fallback_preserved", "category": "retained_requirement", "run": check_default_fallback},
    {"id": "router.region_route_fields_stay_together", "category": "added_route_layer", "run": check_region_route_fields},
    {"id": "router.catalogue_alias_removed", "category": "deleted_alias", "run": check_catalogue_alias_removed},
    {"id": "router.unknown_service_rejected", "category": "error_behavior", "run": check_unknown_service_rejected},
]
