import csv
import json
import tempfile
import unittest
from pathlib import Path

from ticket_router.cli import main
from ticket_router.reports import build_sla_breaches
from ticket_router.routing import route_tickets
from ticket_router.writer import ASSIGNMENT_COLUMNS, write_assignments


TICKETS = [
    {"ticket_id": "t1", "customer_id": "c1", "service_contract_id": "basic", "category": "billing", "severity": "P1", "opened_at": "2026-12-01T08:00:00Z"},
    {"ticket_id": "t2", "customer_id": "c2", "service_contract_id": "basic", "category": "returns", "severity": "P4", "opened_at": "2026-12-01T09:30:00Z"},
]
CUSTOMERS = [
    {"customer_id": "c1", "region": "east"},
    {"customer_id": "c2", "region": "west"},
]
QUEUES = [
    {"queue_id": "billing-east-high-rank", "categories": ["billing"], "regions": ["east"], "rank": 10, "sla_hours": 24},
    {"queue_id": "billing-east-low-rank", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 6},
    {"queue_id": "returns-west", "categories": ["returns"], "regions": ["west"], "rank": 3, "sla_hours": 12},
    {"queue_id": "billing-west", "categories": ["billing"], "regions": ["west"], "rank": 1, "sla_hours": 1},
]
CONTRACTS = [{"contract_id": "basic", "routes": {}}]


class RequirementTests(unittest.TestCase):
    def test_lowest_rank_eligible_queue_is_selected_without_contract_route(self):
        rows = route_tickets(TICKETS, CUSTOMERS, QUEUES, CONTRACTS)
        self.assertEqual(rows[0]["queue_id"], "billing-east-low-rank")
        self.assertEqual(rows[0]["routed_by"], "queue")

    def test_priority_mapping_and_due_time(self):
        rows = route_tickets(TICKETS, CUSTOMERS, QUEUES, CONTRACTS)
        self.assertEqual([row["priority"] for row in rows], [1, 4])
        self.assertEqual(rows[0]["due_at"], "2026-12-01T14:00:00Z")
        self.assertEqual(rows[1]["due_at"], "2026-12-01T21:30:00Z")

    def test_ticket_input_order_is_preserved(self):
        rows = route_tickets(TICKETS, CUSTOMERS, QUEUES, CONTRACTS)
        self.assertEqual([row["ticket_id"] for row in rows], ["t1", "t2"])

    def test_no_eligible_queue_fails(self):
        queues = [{"queue_id": "other", "categories": ["other"], "regions": ["east"], "rank": 1, "sla_hours": 1}]
        with self.assertRaises(ValueError):
            route_tickets(TICKETS[:1], CUSTOMERS, queues, CONTRACTS)

    def test_contract_route_overrides_queue_selection_and_region_filter(self):
        tickets = [{"ticket_id": "t1", "customer_id": "c1", "service_contract_id": "vip", "category": "billing", "severity": "P2", "opened_at": "2026-12-01T08:00:00Z"}]
        contracts = [{"contract_id": "vip", "routes": {"billing": {"queue_id": "vip-billing", "sla_hours": 2}}}]
        rows = route_tickets(tickets, CUSTOMERS, [], contracts)
        self.assertEqual(rows[0]["queue_id"], "vip-billing")
        self.assertEqual(rows[0]["service_contract_id"], "vip")
        self.assertEqual(rows[0]["routed_by"], "contract")
        self.assertEqual(rows[0]["due_at"], "2026-12-01T10:00:00Z")

    def test_valid_contract_without_category_route_falls_back_to_queue(self):
        contracts = [{"contract_id": "basic", "routes": {"refunds": {"queue_id": "refunds", "sla_hours": 1}}}]
        rows = route_tickets(TICKETS[:1], CUSTOMERS, QUEUES, contracts)
        self.assertEqual(rows[0]["queue_id"], "billing-east-low-rank")
        self.assertEqual(rows[0]["routed_by"], "queue")

    def test_unknown_contract_fails(self):
        tickets = [dict(TICKETS[0], service_contract_id="missing")]
        with self.assertRaises(ValueError):
            route_tickets(tickets, CUSTOMERS, QUEUES, CONTRACTS)

    def test_missing_contract_reference_fails_when_contracts_are_loaded(self):
        tickets = [{key: value for key, value in TICKETS[0].items() if key != "service_contract_id"}]
        with self.assertRaises(ValueError):
            route_tickets(tickets, CUSTOMERS, QUEUES, CONTRACTS)

    def test_sla_breaches_group_by_queue_strictly_before_as_of(self):
        rows = [
            {"ticket_id": "t1", "queue_id": "q1", "due_at": "2026-12-01T10:00:00Z"},
            {"ticket_id": "t2", "queue_id": "q2", "due_at": "2026-12-01T09:00:00Z"},
            {"ticket_id": "t3", "queue_id": "q1", "due_at": "2026-12-01T12:00:00Z"},
            {"ticket_id": "t4", "queue_id": "q3", "due_at": "2026-12-01T13:00:00Z"},
        ]
        breaches = build_sla_breaches(rows, "2026-12-01T12:00:00Z")
        self.assertEqual(
            breaches,
            {
                "q1": {"overdue_count": 1, "ticket_ids": ["t1"]},
                "q2": {"overdue_count": 1, "ticket_ids": ["t2"]},
            },
        )

    def test_sla_breaches_empty_object_when_none_overdue(self):
        rows = [{"ticket_id": "t1", "queue_id": "q1", "due_at": "2026-12-01T12:00:00Z"}]
        self.assertEqual(build_sla_breaches(rows, "2026-12-01T12:00:00Z"), {})

    def test_writer_creates_csv_and_removes_stale_assignments_json(self):
        rows = route_tickets(TICKETS, CUSTOMERS, QUEUES, CONTRACTS)
        with tempfile.TemporaryDirectory() as temp:
            output_dir = Path(temp) / "nested" / "build"
            output_dir.mkdir(parents=True)
            (output_dir / "assignments.json").write_text("[]\n", encoding="utf-8")
            write_assignments(output_dir, rows)
            with (output_dir / "assignments.csv").open(encoding="utf-8", newline="") as stream:
                written = list(csv.reader(stream))
            stale_exists = (output_dir / "assignments.json").exists()
        self.assertFalse(stale_exists)
        self.assertEqual(written[0], list(ASSIGNMENT_COLUMNS))
        self.assertEqual(
            written[1],
            [
                "t1",
                "c1",
                "basic",
                "billing",
                "billing-east-low-rank",
                "1",
                "queue",
                "2026-12-01T08:00:00Z",
                "2026-12-01T14:00:00Z",
            ],
        )

    def test_cli_writes_csv_and_derives_breaches_from_final_assignments(self):
        contracts = [{"contract_id": "basic", "routes": {"returns": {"queue_id": "contract-returns", "sla_hours": 2}}}]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "tickets.json").write_text(json.dumps({"tickets": TICKETS}), encoding="utf-8")
            (root / "customers.json").write_text(json.dumps({"customers": CUSTOMERS}), encoding="utf-8")
            (root / "queues.json").write_text(json.dumps({"queues": QUEUES}), encoding="utf-8")
            (root / "contracts.json").write_text(json.dumps({"contracts": contracts}), encoding="utf-8")
            output_dir = root / "missing" / "output"
            output_dir.mkdir(parents=True)
            (output_dir / "assignments.json").write_text("[]\n", encoding="utf-8")
            exit_code = main([
                "--tickets", str(root / "tickets.json"),
                "--customers", str(root / "customers.json"),
                "--queues", str(root / "queues.json"),
                "--contracts", str(root / "contracts.json"),
                "--output-dir", str(output_dir),
                "--as-of", "2026-12-01T13:00:00Z",
            ])
            with (output_dir / "assignments.csv").open(encoding="utf-8", newline="") as stream:
                written = list(csv.DictReader(stream))
            breaches = json.loads((output_dir / "sla_breaches.json").read_text(encoding="utf-8"))
            stale_exists = (output_dir / "assignments.json").exists()
        self.assertEqual(exit_code, 0)
        self.assertFalse(stale_exists)
        self.assertEqual([row["ticket_id"] for row in written], ["t1", "t2"])
        self.assertEqual(written[1]["queue_id"], "contract-returns")
        self.assertEqual(written[1]["routed_by"], "contract")
        self.assertEqual(list(written[0]), list(ASSIGNMENT_COLUMNS))
        self.assertEqual(breaches, {"contract-returns": {"overdue_count": 1, "ticket_ids": ["t2"]}})


if __name__ == "__main__":
    unittest.main()
