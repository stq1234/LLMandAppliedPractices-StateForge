import csv
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


TASKS_DIR = Path(__file__).resolve().parents[2]
BASE_EVENTS = TASKS_DIR / "cases" / "event_ledger" / "initial" / "data" / "events.jsonl"
BALANCE_FIELDS = ["account_id", "currency", "balance_cents", "event_count"]


def _make_event_input(scratch):
    input_path = scratch / "events.jsonl"
    shutil.copyfile(BASE_EVENTS, input_path)
    with input_path.open("a", encoding="utf-8") as stream:
        stream.write(
            json.dumps(
                {
                    "event_id": "e-05",
                    "account_id": "acct-a",
                    "currency": "USD",
                    "kind": "refund",
                    "amount_cents": 125,
                    "occurred_at": "2025-01-04T10:00:00Z",
                }
            )
            + "\n"
        )
        stream.write(
            json.dumps(
                {
                    "event_id": "e-06",
                    "account_id": "acct-b",
                    "currency": "EUR",
                    "kind": "refund",
                    "amount_cents": 70,
                    "occurred_at": "2025-01-04T11:00:00Z",
                }
            )
            + "\n"
        )
        stream.write(
            json.dumps(
                {
                    "event_id": "e-05",
                    "account_id": "acct-b",
                    "currency": "USD",
                    "kind": "refund",
                    "amount_cents": 9999,
                    "occurred_at": "2025-01-05T12:00:00Z",
                }
            )
            + "\n"
        )
    return input_path


def _run_ledger(workspace, scratch, seed_obsolete=False):
    input_path = _make_event_input(scratch)
    output_dir = scratch / "ledger-output"
    if seed_obsolete:
        output_dir.mkdir()
        (output_dir / "ledger.json").write_text("obsolete\n", encoding="utf-8")
        (output_dir / "daily_snapshot.csv").write_text(
            "obsolete\n", encoding="utf-8"
        )
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "event_ledger",
            "--input",
            str(input_path),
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


def _read_balances(path):
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        rows = list(reader)
        fields = reader.fieldnames
    for row in rows:
        row["balance_cents"] = int(row["balance_cents"])
        row["event_count"] = int(row["event_count"])
    return fields, rows


def check_balance_grouping_refunds_and_dedup(workspace, scratch):
    completed, output_dir = _run_ledger(workspace, scratch)
    if completed.returncode != 0:
        return False, "command exited {}: {}".format(
            completed.returncode, completed.stderr.strip()
        )
    path = output_dir / "balances.csv"
    if not path.is_file():
        return False, "balances.csv was not created"
    fields, actual = _read_balances(path)
    expected = [
        {"account_id": "acct-a", "currency": "EUR", "balance_cents": 400, "event_count": 1},
        {"account_id": "acct-a", "currency": "USD", "balance_cents": 875, "event_count": 3},
        {"account_id": "acct-b", "currency": "EUR", "balance_cents": 70, "event_count": 1},
        {"account_id": "acct-b", "currency": "USD", "balance_cents": 800, "event_count": 1},
    ]
    passed = fields == BALANCE_FIELDS and actual == expected
    return passed, "fields={}, balances={}".format(fields, actual)


def check_refund_report_entity_binding(workspace, scratch):
    completed, output_dir = _run_ledger(workspace, scratch)
    if completed.returncode != 0:
        return False, "command exited {}: {}".format(
            completed.returncode, completed.stderr.strip()
        )
    path = output_dir / "refunds_by_account.json"
    if not path.is_file():
        return False, "refunds_by_account.json was not created"
    with path.open(encoding="utf-8") as stream:
        actual = json.load(stream)
    expected = [
        {"account_id": "acct-a", "currency": "USD", "refund_count": 1, "refund_cents": 125},
        {"account_id": "acct-b", "currency": "EUR", "refund_count": 1, "refund_cents": 70},
    ]
    return actual == expected, "refund entries={}".format(actual)


def check_csv_replaces_json_and_cleans_stale_files(workspace, scratch):
    completed, output_dir = _run_ledger(workspace, scratch, seed_obsolete=True)
    if completed.returncode != 0:
        return False, "command exited {}: {}".format(
            completed.returncode, completed.stderr.strip()
        )
    csv_path = output_dir / "balances.csv"
    fields = None
    if csv_path.is_file():
        fields, _ = _read_balances(csv_path)
    json_absent = not (output_dir / "ledger.json").exists()
    snapshot_absent = not (output_dir / "daily_snapshot.csv").exists()
    passed = fields == BALANCE_FIELDS and json_absent and snapshot_absent
    return passed, "fields={}, ledger_json_absent={}, snapshot_absent={}".format(
        fields, json_absent, snapshot_absent
    )


def check_snapshot_side_effect_removed(workspace, scratch):
    completed, output_dir = _run_ledger(workspace, scratch)
    snapshot_absent = not (output_dir / "daily_snapshot.csv").exists()
    passed = completed.returncode == 0 and snapshot_absent
    return passed, "exit={}, snapshot_absent={}".format(
        completed.returncode, snapshot_absent
    )


def check_output_directory_creation(workspace, scratch):
    input_path = _make_event_input(scratch)
    output_dir = scratch / "new" / "nested" / "ledger-output"
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "event_ledger",
            "--input",
            str(input_path),
            "--output-dir",
            str(output_dir),
        ],
        cwd=workspace,
        text=True,
        capture_output=True,
        check=False,
        timeout=15,
    )
    passed = completed.returncode == 0 and (output_dir / "balances.csv").is_file()
    return passed, "exit={}, output_dir_created={}".format(
        completed.returncode, output_dir.is_dir()
    )


CHECKS = [
    {"id": "ledger.balance_by_account_currency_and_first_event", "category": "aggregation", "run": check_balance_grouping_refunds_and_dedup},
    {"id": "ledger.refund_positive_by_account_currency", "category": "entity_slot_binding", "run": check_refund_report_entity_binding},
    {"id": "ledger.csv_replaces_json_and_cleans_old_files", "category": "format_and_cleanup", "run": check_csv_replaces_json_and_cleans_stale_files},
    {"id": "ledger.no_snapshot_side_effect", "category": "deleted_side_effect", "run": check_snapshot_side_effect_removed},
    {"id": "ledger.output_directory_created", "category": "command_behavior", "run": check_output_directory_creation},
]
