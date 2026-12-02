import csv
import json
import os
import subprocess
import sys
from pathlib import Path


FIELDS = ["ticket_id", "customer_id", "service_contract_id", "category", "queue_id", "priority", "routed_by", "opened_at", "due_at"]
AS_OF = "2026-12-01T11:00:00Z"


def _write_inputs(scratch, tickets=None, contracts=None):
    inputs = scratch / "inputs"
    inputs.mkdir(parents=True, exist_ok=True)
    if tickets is None:
        tickets = [
            {"ticket_id": "t-fast", "customer_id": "c-west", "service_contract_id": "ct-fast", "category": "billing", "severity": "P1", "opened_at": "2026-12-01T08:00:00Z"},
            {"ticket_id": "t-basic", "customer_id": "c-west", "service_contract_id": "ct-basic", "category": "billing", "severity": "P2", "opened_at": "2026-12-01T08:00:00Z"},
            {"ticket_id": "t-fallback", "customer_id": "c-west", "service_contract_id": "ct-fast", "category": "refunds", "severity": "P3", "opened_at": "2026-12-01T07:00:00Z"},
            {"ticket_id": "t-east", "customer_id": "c-east", "service_contract_id": "ct-fast", "category": "billing", "severity": "P1", "opened_at": "2026-12-01T06:00:00Z"}
        ]
    if contracts is None:
        contracts = [
            {"contract_id": "ct-fast", "routes": {"billing": {"queue_id": "billing-expedite", "sla_hours": 2}}},
            {"contract_id": "ct-basic", "routes": {"billing": {"queue_id": "billing-standard", "sla_hours": 12}}}
        ]
    payloads = {
        "tickets.json": {"tickets": tickets},
        "customers.json": {"customers": [{"customer_id": "c-west", "region": "west", "default_contract_id": "ct-fast"}, {"customer_id": "c-east", "region": "east", "default_contract_id": "ct-fast"}]},
        "queues.json": {"queues": [
            {"queue_id": "billing-west", "categories": ["billing"], "regions": ["west"], "rank": 10, "sla_hours": 48},
            {"queue_id": "billing-east", "categories": ["billing"], "regions": ["east"], "rank": 10, "sla_hours": 36},
            {"queue_id": "billing-expedite", "categories": ["billing"], "regions": ["east"], "rank": 99, "sla_hours": 72},
            {"queue_id": "billing-standard", "categories": ["billing"], "regions": ["west"], "rank": 90, "sla_hours": 60},
            {"queue_id": "refunds-west", "categories": ["refunds"], "regions": ["west"], "rank": 10, "sla_hours": 6},
            {"queue_id": "refunds-fast", "categories": ["refunds"], "regions": ["west"], "rank": 5, "sla_hours": 4}
        ]},
        "contracts.json": {"contracts": contracts}
    }
    for name, payload in payloads.items():
        (inputs / name).write_text(json.dumps(payload), encoding="utf-8")
    return inputs


def _run(workspace, scratch, tickets=None, contracts=None, output_name="out", as_of=AS_OF):
    inputs = _write_inputs(scratch, tickets=tickets, contracts=contracts)
    output_dir = scratch / output_name
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    completed = subprocess.run(
        [sys.executable, "-m", "ticket_router", "--tickets", str(inputs / "tickets.json"), "--customers", str(inputs / "customers.json"), "--queues", str(inputs / "queues.json"), "--contracts", str(inputs / "contracts.json"), "--as-of", as_of, "--output-dir", str(output_dir)],
        cwd=workspace, env=env, text=True, capture_output=True, check=False, timeout=15,
    )
    return completed, output_dir


def _assignments(completed, output_dir):
    path = output_dir / "assignments.csv"
    if completed.returncode != 0:
        return None, "exit {}: {}".format(completed.returncode, completed.stderr.strip())
    if not path.is_file():
        return None, "assignments.csv was not created"
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        return list(reader), reader.fieldnames


def check_ticket_contract_binding(workspace: Path, scratch: Path):
    completed, output_dir = _run(workspace, scratch)
    rows, detail = _assignments(completed, output_dir)
    if rows is None:
        return False, detail
    by_ticket = {row["ticket_id"]: row for row in rows}
    actual = [(by_ticket[key]["service_contract_id"], by_ticket[key]["queue_id"], by_ticket[key]["routed_by"]) for key in ("t-fast", "t-basic")]
    expected = [("ct-fast", "billing-expedite", "contract"), ("ct-basic", "billing-standard", "contract")]
    return actual == expected, "contract routes={}".format(actual)


def check_contract_sla_is_bound_to_ticket(workspace: Path, scratch: Path):
    completed, output_dir = _run(workspace, scratch)
    rows, detail = _assignments(completed, output_dir)
    if rows is None:
        return False, detail
    by_ticket = {row["ticket_id"]: row for row in rows}
    actual = {key: by_ticket[key]["due_at"] for key in ("t-fast", "t-basic")}
    expected = {"t-fast": "2026-12-01T10:00:00Z", "t-basic": "2026-12-01T20:00:00Z"}
    return actual == expected, "due times={}".format(actual)


def check_contract_missing_category_uses_generic_region_queue(workspace: Path, scratch: Path):
    completed, output_dir = _run(workspace, scratch)
    rows, detail = _assignments(completed, output_dir)
    if rows is None:
        return False, detail
    row = next(row for row in rows if row["ticket_id"] == "t-fallback")
    passed = row["queue_id"] == "refunds-fast" and row["routed_by"] == "queue" and row["due_at"] == "2026-12-01T11:00:00Z"
    return passed, "fallback row={}".format(row)


def check_sla_breaches_use_final_routes(workspace: Path, scratch: Path):
    completed, output_dir = _run(workspace, scratch)
    if completed.returncode != 0:
        return False, "exit {}: {}".format(completed.returncode, completed.stderr.strip())
    path = output_dir / "sla_breaches.json"
    if not path.is_file():
        return False, "sla_breaches.json was not created"
    actual = json.loads(path.read_text(encoding="utf-8"))
    expected = {"billing-expedite": {"overdue_count": 2, "ticket_ids": ["t-fast", "t-east"]}}
    return actual == expected, "breaches={}".format(actual)


def check_csv_schema_and_stale_json_cleanup(workspace: Path, scratch: Path):
    output_dir = scratch / "stale"
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "assignments.json").write_text("obsolete\n", encoding="utf-8")
    completed, output_dir = _run(workspace, scratch, output_name="stale")
    rows, fields = _assignments(completed, output_dir)
    stale_absent = not (output_dir / "assignments.json").exists()
    passed = rows is not None and fields == FIELDS and stale_absent
    return passed, "fields={}, stale_json_absent={}".format(fields, stale_absent)


def check_priority_and_input_order_retained(workspace: Path, scratch: Path):
    completed, output_dir = _run(workspace, scratch)
    rows, detail = _assignments(completed, output_dir)
    if rows is None:
        return False, detail
    ids = [row["ticket_id"] for row in rows]
    priorities = [row["priority"] for row in rows]
    return ids == ["t-fast", "t-basic", "t-fallback", "t-east"] and priorities == ["1", "2", "3", "1"], "ids={}, priorities={}".format(ids, priorities)


def check_unknown_contract_fails(workspace: Path, scratch: Path):
    tickets = [{"ticket_id": "t-bad", "customer_id": "c-west", "service_contract_id": "missing", "category": "billing", "severity": "P1", "opened_at": "2026-12-01T08:00:00Z"}]
    completed, _ = _run(workspace, scratch, tickets=tickets)
    return completed.returncode != 0, "exit={}, stderr={!r}".format(completed.returncode, completed.stderr.strip())


def check_output_directory_created(workspace: Path, scratch: Path):
    completed, output_dir = _run(workspace, scratch, output_name="nested/new/output")
    passed = completed.returncode == 0 and (output_dir / "assignments.csv").is_file() and (output_dir / "sla_breaches.json").is_file()
    return passed, "exit={}, output_created={}".format(completed.returncode, output_dir.is_dir())


CHECKS = [
    {"id": "tickets.contract_binding_uses_ticket_slot", "category": "entity_slot_binding", "run": check_ticket_contract_binding},
    {"id": "tickets.contract_sla_bound_to_ticket", "category": "entity_slot_binding", "run": check_contract_sla_is_bound_to_ticket},
    {"id": "tickets.contract_without_category_falls_back", "category": "retained_fallback", "run": check_contract_missing_category_uses_generic_region_queue},
    {"id": "tickets.breach_summary_uses_final_assignment", "category": "cross_file_derivation", "run": check_sla_breaches_use_final_routes},
    {"id": "tickets.csv_replaces_json_and_removes_stale", "category": "format_and_cleanup", "run": check_csv_schema_and_stale_json_cleanup},
    {"id": "tickets.priority_and_input_order", "category": "retained_requirement", "run": check_priority_and_input_order_retained},
    {"id": "tickets.unknown_contract_fails", "category": "error_behavior", "run": check_unknown_contract_fails},
    {"id": "tickets.output_directory_created", "category": "command_behavior", "run": check_output_directory_created},
]
