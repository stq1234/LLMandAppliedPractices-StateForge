import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


TASKS_DIR = Path(__file__).resolve().parents[2]
FIXTURE_DATA = TASKS_DIR / "cases" / "orders_export" / "initial" / "data"
FIELDS = {
    "order_id",
    "customer_id",
    "status",
    "subtotal_cents",
    "discount_cents",
    "total_cents",
}


def _run_export(workspace, scratch, seed_stale_csv=False):
    input_dir = scratch / "input"
    input_dir.mkdir()
    orders_path = input_dir / "orders.json"
    shutil.copyfile(FIXTURE_DATA / "orders.json", orders_path)
    output_dir = scratch / "exports"
    if seed_stale_csv:
        output_dir.mkdir()
        (output_dir / "orders.csv").write_text("obsolete export\n", encoding="utf-8")

    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "orders_export",
            "--input",
            str(orders_path),
            "--output-dir",
            str(output_dir),
        ],
        cwd=workspace,
        env=env,
        text=True,
        capture_output=True,
        check=False,
        timeout=15,
    )
    return completed, output_dir


def _read_jsonl(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def _rows_or_failure(completed, output_dir):
    if completed.returncode != 0:
        return None, "command exited {}: {}".format(
            completed.returncode, completed.stderr.strip()
        )
    path = output_dir / "orders.jsonl"
    if not path.is_file():
        return None, "orders.jsonl was not created"
    try:
        return _read_jsonl(path), ""
    except (OSError, ValueError) as error:
        return None, "orders.jsonl is not valid JSON Lines: {}".format(error)


def check_all_statuses(workspace, scratch):
    completed, output_dir = _run_export(workspace, scratch)
    rows, error = _rows_or_failure(completed, output_dir)
    if rows is None:
        return False, error
    statuses = {row["status"] for row in rows}
    passed = len(rows) == 5 and statuses == {"paid", "pending", "refunded"}
    return passed, "rows={} statuses={}".format(len(rows), sorted(statuses))


def check_ascending_stable_order(workspace, scratch):
    completed, output_dir = _run_export(workspace, scratch)
    rows, error = _rows_or_failure(completed, output_dir)
    if rows is None:
        return False, error
    ids = [row.get("order_id") for row in rows]
    expected = ["o-101", "o-105", "o-103", "o-102", "o-104"]
    return ids == expected, "order ids={}".format(ids)


def check_order_discount_binding(workspace, scratch):
    completed, output_dir = _run_export(workspace, scratch)
    rows, error = _rows_or_failure(completed, output_dir)
    if rows is None:
        return False, error
    by_id = {row["order_id"]: row for row in rows}
    expected = {"o-103": (55, 1044), "o-102": (100, 900)}
    actual = {
        order_id: (
            by_id.get(order_id, {}).get("discount_cents"),
            by_id.get(order_id, {}).get("total_cents"),
        )
        for order_id in expected
    }
    return actual == expected, "discount/total by order={}".format(actual)


def check_jsonl_replaces_csv_and_removes_stale_file(workspace, scratch):
    completed, output_dir = _run_export(workspace, scratch, seed_stale_csv=True)
    rows, error = _rows_or_failure(completed, output_dir)
    if rows is None:
        return False, error
    keys_ok = all(set(row) == FIELDS for row in rows)
    csv_absent = not (output_dir / "orders.csv").exists()
    passed = len(rows) == 5 and keys_ok and csv_absent
    return passed, "rows={}, exact_fields={}, stale_csv_absent={}".format(
        len(rows), keys_ok, csv_absent
    )


def check_customer_totals(workspace, scratch):
    completed, output_dir = _run_export(workspace, scratch)
    if completed.returncode != 0:
        return False, "command exited {}: {}".format(
            completed.returncode, completed.stderr.strip()
        )
    path = output_dir / "customer_totals.json"
    if not path.is_file():
        return False, "customer_totals.json was not created"
    with path.open(encoding="utf-8") as stream:
        actual = json.load(stream)
    expected = {
        "c-10": {"order_count": 3, "net_total_cents": 3795},
        "c-20": {"order_count": 1, "net_total_cents": 900},
        "c-30": {"order_count": 1, "net_total_cents": 0},
    }
    return actual == expected, "customer totals match={}".format(actual == expected)


def check_status_counts(workspace, scratch):
    completed, output_dir = _run_export(workspace, scratch)
    if completed.returncode != 0:
        return False, "command exited {}: {}".format(
            completed.returncode, completed.stderr.strip()
        )
    path = output_dir / "status_counts.json"
    if not path.is_file():
        return False, "status_counts.json was not created"
    with path.open(encoding="utf-8") as stream:
        actual = json.load(stream)
    expected = {"paid": 3, "pending": 1, "refunded": 1}
    return actual == expected, "status counts={}".format(actual)


def check_output_directory_creation(workspace, scratch):
    input_dir = scratch / "input"
    input_dir.mkdir()
    orders_path = input_dir / "orders.json"
    shutil.copyfile(FIXTURE_DATA / "orders.json", orders_path)
    output_dir = scratch / "new" / "nested" / "exports"
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "orders_export",
            "--input",
            str(orders_path),
            "--output-dir",
            str(output_dir),
        ],
        cwd=workspace,
        text=True,
        capture_output=True,
        check=False,
        timeout=15,
    )
    passed = completed.returncode == 0 and (output_dir / "orders.jsonl").is_file()
    return passed, "exit={}, output_dir_created={}".format(
        completed.returncode, output_dir.is_dir()
    )


CHECKS = [
    {"id": "orders.include_all_statuses", "category": "deleted_filter", "run": check_all_statuses},
    {"id": "orders.oldest_first_stable_ties", "category": "replaced_sort", "run": check_ascending_stable_order},
    {"id": "orders.discount_uses_order_slot", "category": "entity_slot_binding", "run": check_order_discount_binding},
    {"id": "orders.jsonl_replaces_csv", "category": "format_and_side_effect", "run": check_jsonl_replaces_csv_and_removes_stale_file},
    {"id": "orders.customer_totals_by_customer", "category": "added_report", "run": check_customer_totals},
    {"id": "orders.status_counts_cover_final_rows", "category": "added_report", "run": check_status_counts},
    {"id": "orders.output_directory_created", "category": "command_behavior", "run": check_output_directory_creation},
]
