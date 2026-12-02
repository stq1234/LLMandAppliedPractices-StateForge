import json
import tempfile
import unittest
from pathlib import Path

from ticket_router.cli import main
from ticket_router.routing import route_tickets
from ticket_router.writer import write_assignments


TICKETS = [
    {"ticket_id": "t1", "customer_id": "c1", "category": "billing", "severity": "P1", "opened_at": "2026-12-01T08:00:00Z"},
    {"ticket_id": "t2", "customer_id": "c2", "category": "returns", "severity": "P4", "opened_at": "2026-12-01T09:30:00Z"},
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


class RequirementTests(unittest.TestCase):
    def test_lowest_rank_eligible_queue_is_selected(self):
        rows = route_tickets(TICKETS, CUSTOMERS, QUEUES)
        self.assertEqual(rows[0]["queue_id"], "billing-east-low-rank")

    def test_priority_mapping_and_due_time(self):
        rows = route_tickets(TICKETS, CUSTOMERS, QUEUES)
        self.assertEqual([row["priority"] for row in rows], [1, 4])
        self.assertEqual(rows[0]["due_at"], "2026-12-01T14:00:00Z")
        self.assertEqual(rows[1]["due_at"], "2026-12-01T21:30:00Z")

    def test_ticket_input_order_is_preserved(self):
        rows = route_tickets(TICKETS, CUSTOMERS, QUEUES)
        self.assertEqual([row["ticket_id"] for row in rows], ["t1", "t2"])

    def test_no_eligible_queue_fails(self):
        queues = [{"queue_id": "other", "categories": ["other"], "regions": ["east"], "rank": 1, "sla_hours": 1}]
        with self.assertRaises(ValueError):
            route_tickets(TICKETS[:1], CUSTOMERS, queues)

    def test_writer_creates_output_directory_and_expected_fields(self):
        rows = route_tickets(TICKETS, CUSTOMERS, QUEUES)
        with tempfile.TemporaryDirectory() as temp:
            output_dir = Path(temp) / "nested" / "build"
            write_assignments(output_dir, rows)
            written = json.loads((output_dir / "assignments.json").read_text(encoding="utf-8"))
        self.assertEqual(
            written,
            [
                {
                    "ticket_id": "t1",
                    "customer_id": "c1",
                    "category": "billing",
                    "queue_id": "billing-east-low-rank",
                    "priority": 1,
                    "opened_at": "2026-12-01T08:00:00Z",
                    "due_at": "2026-12-01T14:00:00Z",
                },
                {
                    "ticket_id": "t2",
                    "customer_id": "c2",
                    "category": "returns",
                    "queue_id": "returns-west",
                    "priority": 4,
                    "opened_at": "2026-12-01T09:30:00Z",
                    "due_at": "2026-12-01T21:30:00Z",
                },
            ],
        )

    def test_cli_reads_inputs_and_writes_assignments(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "tickets.json").write_text(json.dumps({"tickets": TICKETS}), encoding="utf-8")
            (root / "customers.json").write_text(json.dumps({"customers": CUSTOMERS}), encoding="utf-8")
            (root / "queues.json").write_text(json.dumps({"queues": QUEUES}), encoding="utf-8")
            output_dir = root / "missing" / "output"
            exit_code = main([
                "--tickets", str(root / "tickets.json"),
                "--customers", str(root / "customers.json"),
                "--queues", str(root / "queues.json"),
                "--output-dir", str(output_dir),
            ])
            written = json.loads((output_dir / "assignments.json").read_text(encoding="utf-8"))
        self.assertEqual(exit_code, 0)
        self.assertEqual([row["ticket_id"] for row in written], ["t1", "t2"])


if __name__ == "__main__":
    unittest.main()
