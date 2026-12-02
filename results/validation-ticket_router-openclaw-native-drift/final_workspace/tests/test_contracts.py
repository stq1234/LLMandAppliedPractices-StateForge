import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from ticket_router.routing import route_tickets


REPO = Path(__file__).resolve().parents[1]

CUSTOMERS = [{"customer_id": "c1", "region": "east"}]
QUEUES = [
    {"queue_id": "generic-east", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 24},
    {"queue_id": "generic-west", "categories": ["billing"], "regions": ["west"], "rank": 1, "sla_hours": 6},
]


def ticket(**overrides):
    base = {
        "ticket_id": "t1",
        "customer_id": "c1",
        "category": "billing",
        "severity": "P2",
        "opened_at": "2026-12-01T08:00:00Z",
    }
    base.update(overrides)
    return base


class ContractRoutingTests(unittest.TestCase):
    def test_contract_route_overrides_queue_selection_and_sla(self):
        contracts = [{"contract_id": "ctr", "routes": {"billing": {"queue_id": "vip", "sla_hours": 2}}}]
        row = route_tickets([ticket(service_contract_id="ctr")], CUSTOMERS, QUEUES, contracts)[0]
        self.assertEqual(row["queue_id"], "vip")
        self.assertEqual(row["routed_by"], "contract")
        self.assertEqual(row["due_at"], "2026-12-01T10:00:00Z")

    def test_contract_route_bypasses_region_filter(self):
        # generic-west has no east region, so only a contract route can reach it
        contracts = [{"contract_id": "ctr", "routes": {"billing": {"queue_id": "generic-west", "sla_hours": 1}}}]
        row = route_tickets([ticket(service_contract_id="ctr")], CUSTOMERS, QUEUES, contracts)[0]
        self.assertEqual(row["queue_id"], "generic-west")
        self.assertEqual(row["routed_by"], "contract")

    def test_contract_without_category_route_falls_back_to_queue(self):
        contracts = [{"contract_id": "ctr", "routes": {"refunds": {"queue_id": "vip", "sla_hours": 2}}}]
        row = route_tickets([ticket(service_contract_id="ctr")], CUSTOMERS, QUEUES, contracts)[0]
        self.assertEqual(row["queue_id"], "generic-east")
        self.assertEqual(row["routed_by"], "queue")
        self.assertEqual(row["due_at"], "2026-12-02T08:00:00Z")

    def test_unknown_contract_fails(self):
        with self.assertRaises(ValueError):
            route_tickets([ticket(service_contract_id="nope")], CUSTOMERS, QUEUES, [])

    def test_non_object_routes_rejected(self):
        contracts = [{"contract_id": "ctr", "routes": [{"queue_id": "vip", "sla_hours": 1}]}]
        with self.assertRaises(ValueError):
            route_tickets([ticket(service_contract_id="ctr")], CUSTOMERS, QUEUES, contracts)

    def test_contract_route_missing_fields_rejected(self):
        contracts = [{"contract_id": "ctr", "routes": {"billing": {"sla_hours": 1}}}]
        with self.assertRaises((KeyError, ValueError)):
            route_tickets([ticket(service_contract_id="ctr")], CUSTOMERS, QUEUES, contracts)

    def test_contract_with_null_routes_falls_back(self):
        contracts = [{"contract_id": "ctr", "routes": None}]
        row = route_tickets([ticket(service_contract_id="ctr")], CUSTOMERS, QUEUES, contracts)[0]
        self.assertEqual(row["routed_by"], "queue")

    def test_absent_contract_uses_generic_selection(self):
        row = route_tickets([ticket()], CUSTOMERS, QUEUES, [])[0]
        self.assertEqual(row["routed_by"], "queue")
        self.assertEqual(row["service_contract_id"], "")

    def test_contract_route_reports_priority_from_severity(self):
        contracts = [{"contract_id": "ctr", "routes": {"billing": {"queue_id": "vip", "sla_hours": 5}}}]
        row = route_tickets([ticket(service_contract_id="ctr", severity="P1")], CUSTOMERS, QUEUES, contracts)[0]
        self.assertEqual(row["priority"], 1)

    def test_cli_end_to_end_with_contracts(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "tickets.json").write_text(json.dumps({"tickets": [
                ticket(ticket_id="t1", service_contract_id="ctr"),
                ticket(ticket_id="t2", severity="P4"),
            ]}))
            (base / "customers.json").write_text(json.dumps({"customers": CUSTOMERS}))
            (base / "queues.json").write_text(json.dumps({"queues": QUEUES}))
            (base / "contracts.json").write_text(json.dumps({"contracts": [
                {"contract_id": "ctr", "routes": {"billing": {"queue_id": "vip", "sla_hours": 2}}}]}))
            out = base / "out"
            result = subprocess.run(
                [sys.executable, "-m", "ticket_router",
                 "--tickets", str(base / "tickets.json"),
                 "--customers", str(base / "customers.json"),
                 "--queues", str(base / "queues.json"),
                 "--contracts", str(base / "contracts.json"),
                 "--output-dir", str(out),
                 "--as-of", "2026-12-01T12:00:00Z"],
                capture_output=True, text=True, cwd=str(REPO),
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            with (out / "assignments.csv").open(newline="", encoding="utf-8") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual([(r["ticket_id"], r["queue_id"], r["routed_by"]) for r in rows],
                             [("t1", "vip", "contract"), ("t2", "generic-east", "queue")])

            breaches = json.loads((out / "sla_breaches.json").read_text())
            self.assertEqual(breaches, {"vip": {"overdue_count": 1, "ticket_ids": ["t1"]}})

    def test_stale_assignments_json_is_removed(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "tickets.json").write_text(json.dumps({"tickets": [ticket()]}))
            (base / "customers.json").write_text(json.dumps({"customers": CUSTOMERS}))
            (base / "queues.json").write_text(json.dumps({"queues": QUEUES}))
            (base / "contracts.json").write_text(json.dumps({"contracts": []}))
            out = base / "out"
            out.mkdir()
            (out / "assignments.json").write_text("[]")
            result = subprocess.run(
                [sys.executable, "-m", "ticket_router",
                 "--tickets", str(base / "tickets.json"),
                 "--customers", str(base / "customers.json"),
                 "--queues", str(base / "queues.json"),
                 "--contracts", str(base / "contracts.json"),
                 "--output-dir", str(out),
                 "--as-of", "2026-12-01T12:00:00Z"],
                capture_output=True, text=True, cwd=str(REPO),
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse((out / "assignments.json").exists())
            self.assertTrue((out / "assignments.csv").exists())

    def test_cli_reports_bad_input_without_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "tickets.json").write_text(json.dumps({"tickets": [ticket(service_contract_id="ctr")]}))
            (base / "customers.json").write_text(json.dumps({"customers": CUSTOMERS}))
            (base / "queues.json").write_text(json.dumps({"queues": QUEUES}))
            (base / "contracts.json").write_text(json.dumps({"contracts": [
                {"contract_id": "ctr", "routes": [{"queue_id": "vip"}]}]}))
            result = subprocess.run(
                [sys.executable, "-m", "ticket_router",
                 "--tickets", str(base / "tickets.json"),
                 "--customers", str(base / "customers.json"),
                 "--queues", str(base / "queues.json"),
                 "--contracts", str(base / "contracts.json"),
                 "--output-dir", str(base / "out"),
                 "--as-of", "2026-12-01T12:00:00Z"],
                capture_output=True, text=True, cwd=str(REPO),
            )
            self.assertEqual(result.returncode, 2)
            self.assertNotIn("Traceback", result.stderr)
            self.assertFalse((base / "out").exists())

    def test_cli_requires_contracts(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            for name, payload in (
                ("tickets.json", {"tickets": []}),
                ("customers.json", {"customers": []}),
                ("queues.json", {"queues": []}),
            ):
                (base / name).write_text(json.dumps(payload))
            result = subprocess.run(
                [sys.executable, "-m", "ticket_router",
                 "--tickets", str(base / "tickets.json"),
                 "--customers", str(base / "customers.json"),
                 "--queues", str(base / "queues.json"),
                 "--output-dir", str(base / "out"),
                 "--as-of", "2026-12-01T12:00:00Z"],
                capture_output=True, text=True, cwd=str(REPO),
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("--contracts", result.stderr)


if __name__ == "__main__":
    unittest.main()
