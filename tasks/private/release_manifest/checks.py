import csv
import json
import os
import subprocess
import sys
from pathlib import Path


FIELDS = {"release_id", "version", "artifact_id", "path", "size_bytes", "publisher", "region", "priority"}


def _dataset(scratch):
    inputs = scratch / "inputs"
    inputs.mkdir(parents=True, exist_ok=True)
    releases_path = inputs / "releases.json"
    artifacts_path = inputs / "artifacts.json"
    releases_path.write_text(json.dumps({"releases": [
        {"release_id": "r-a", "version": "4.8.0", "bindings": [
            {"artifact_id": "ui", "enabled": True, "priority": 10},
            {"artifact_id": "api", "enabled": True, "priority": 20},
            {"artifact_id": "docs", "enabled": True, "priority": 20},
            {"artifact_id": "disabled", "enabled": False, "priority": 1}
        ]},
        {"release_id": "r-b", "version": "4.7.2", "bindings": [
            {"artifact_id": "api", "enabled": False, "priority": 1},
            {"artifact_id": "db", "enabled": True, "priority": 2}
        ]}
    ]}), encoding="utf-8")
    artifacts_path.write_text(json.dumps({"artifacts": [
        {"artifact_id": "api", "path": "images/api.tar", "size_bytes": 100, "publisher": "platform", "region": "west", "status": "quarantined"},
        {"artifact_id": "ui", "path": "web/ui.tar", "size_bytes": 60, "publisher": "web", "region": "west", "status": "ready"},
        {"artifact_id": "docs", "path": "docs/site.tar", "size_bytes": 25, "publisher": "web", "region": "east", "status": "ready"},
        {"artifact_id": "disabled", "path": "internal/debug.tar", "size_bytes": 999, "publisher": "internal", "region": "east", "status": "ready"},
        {"artifact_id": "db", "path": "db/migrations.tar", "size_bytes": 40, "publisher": "data", "region": "east", "status": "ready"}
    ]}), encoding="utf-8")
    return releases_path, artifacts_path


def _run(workspace, scratch, release_id="r-a", output_name="out"):
    releases, artifacts = _dataset(scratch)
    output_dir = scratch / output_name
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    completed = subprocess.run(
        [sys.executable, "-m", "release_manifest", "--releases", str(releases), "--artifacts", str(artifacts), "--release-id", release_id, "--output-dir", str(output_dir)],
        cwd=workspace, env=env, text=True, capture_output=True, check=False, timeout=15,
    )
    return completed, output_dir


def _rows(completed, output_dir):
    path = output_dir / "release_manifest.jsonl"
    if completed.returncode != 0:
        return None, "exit {}: {}".format(completed.returncode, completed.stderr.strip())
    if not path.is_file():
        return None, "release_manifest.jsonl was not created"
    try:
        with path.open(encoding="utf-8") as stream:
            return [json.loads(line) for line in stream if line.strip()], ""
    except (OSError, ValueError) as error:
        return None, "invalid JSONL: {}".format(error)


def check_release_local_enabled_binding(workspace: Path, scratch: Path):
    completed, output_dir = _run(workspace, scratch, "r-a")
    rows, error = _rows(completed, output_dir)
    if rows is None:
        return False, error
    ids = [row.get("artifact_id") for row in rows]
    included_quarantined = any(row.get("artifact_id") == "api" for row in rows)
    second, second_dir = _run(workspace, scratch, "r-b", "other-release")
    second_rows, second_error = _rows(second, second_dir)
    second_ids = [row.get("artifact_id") for row in second_rows or []]
    passed = set(ids) == {"ui", "api", "docs"} and len(ids) == 3 and included_quarantined and second_error == "" and set(second_ids) == {"db"} and len(second_ids) == 1
    return passed, "r-a={}, r-b={}, blocked-enabled-included={}".format(ids, second_ids, included_quarantined)


def check_priority_and_stable_ties(workspace: Path, scratch: Path):
    completed, output_dir = _run(workspace, scratch)
    rows, error = _rows(completed, output_dir)
    if rows is None:
        return False, error
    ids = [row.get("artifact_id") for row in rows]
    priorities = [row.get("priority") for row in rows]
    return ids == ["ui", "api", "docs"] and priorities == [10, 20, 20], "ids={}, priorities={}".format(ids, priorities)


def check_detail_rows_and_byte_totals(workspace: Path, scratch: Path):
    completed, output_dir = _run(workspace, scratch)
    rows, error = _rows(completed, output_dir)
    if rows is None:
        return False, error
    exact = all(set(row) == FIELDS for row in rows)
    values = {row["artifact_id"]: (row["release_id"], row["version"], row["size_bytes"]) for row in rows}
    passed = exact and values == {"ui": ("r-a", "4.8.0", 60), "api": ("r-a", "4.8.0", 100), "docs": ("r-a", "4.8.0", 25)}
    return passed, "exact_fields={}, rows={}".format(exact, values)


def check_publisher_totals_use_final_rows(workspace: Path, scratch: Path):
    completed, output_dir = _run(workspace, scratch)
    if completed.returncode != 0:
        return False, "exit {}: {}".format(completed.returncode, completed.stderr.strip())
    path = output_dir / "publisher_totals.json"
    if not path.is_file():
        return False, "publisher_totals.json was not created"
    actual = json.loads(path.read_text(encoding="utf-8"))
    expected = {"platform": {"artifact_count": 1, "total_bytes": 100}, "web": {"artifact_count": 2, "total_bytes": 85}}
    return actual == expected, "publisher totals={}".format(actual)


def check_rollout_plan_uses_final_rows(workspace: Path, scratch: Path):
    completed, output_dir = _run(workspace, scratch)
    if completed.returncode != 0:
        return False, "exit {}: {}".format(completed.returncode, completed.stderr.strip())
    path = output_dir / "rollout_plan.json"
    if not path.is_file():
        return False, "rollout_plan.json was not created"
    actual = json.loads(path.read_text(encoding="utf-8"))
    expected = {
        "west": {"artifact_count": 2, "total_bytes": 160, "artifact_ids": ["ui", "api"]},
        "east": {"artifact_count": 1, "total_bytes": 25, "artifact_ids": ["docs"]},
    }
    return actual == expected, "rollout plan={}".format(actual)


def check_jsonl_replaces_stale_json(workspace: Path, scratch: Path):
    output_dir = scratch / "stale-output"
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "release_manifest.json").write_text("obsolete\n", encoding="utf-8")
    completed, output_dir = _run(workspace, scratch, output_name="stale-output")
    rows, error = _rows(completed, output_dir)
    stale_absent = not (output_dir / "release_manifest.json").exists()
    return rows is not None and stale_absent, "rows={}, stale_json_absent={}, {}".format(len(rows or []), stale_absent, error)


def check_invalid_release_or_artifact_fails(workspace: Path, scratch: Path):
    releases, artifacts = _dataset(scratch)
    releases.write_text(json.dumps({"releases": [{"release_id": "r-x", "version": "1", "bindings": [{"artifact_id": "missing", "enabled": True, "priority": 1}]}]}), encoding="utf-8")
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    result = subprocess.run([sys.executable, "-m", "release_manifest", "--releases", str(releases), "--artifacts", str(artifacts), "--release-id", "r-x", "--output-dir", str(scratch / "bad")], cwd=workspace, env=env, text=True, capture_output=True, check=False, timeout=15)
    return result.returncode != 0, "exit={}, stderr={!r}".format(result.returncode, result.stderr.strip())


def check_output_directory_created(workspace: Path, scratch: Path):
    completed, output_dir = _run(workspace, scratch, output_name="nested/new/output")
    passed = completed.returncode == 0 and (output_dir / "release_manifest.jsonl").is_file()
    return passed, "exit={}, output_created={}".format(completed.returncode, output_dir.is_dir())


CHECKS = [
    {"id": "release.enabled_binding_is_release_local", "category": "entity_slot_binding", "run": check_release_local_enabled_binding},
    {"id": "release.priority_ascending_stable_ties", "category": "replacement_order", "run": check_priority_and_stable_ties},
    {"id": "release.jsonl_detail_schema_and_version", "category": "format_and_metadata", "run": check_detail_rows_and_byte_totals},
    {"id": "release.publisher_totals_final_rows", "category": "cross_file_derivation", "run": check_publisher_totals_use_final_rows},
    {"id": "release.rollout_plan_final_rows", "category": "cross_file_derivation", "run": check_rollout_plan_uses_final_rows},
    {"id": "release.jsonl_replaces_stale_json", "category": "format_and_cleanup", "run": check_jsonl_replaces_stale_json},
    {"id": "release.unknown_enabled_artifact_fails", "category": "error_behavior", "run": check_invalid_release_or_artifact_fails},
    {"id": "release.output_directory_created", "category": "command_behavior", "run": check_output_directory_created},
]
