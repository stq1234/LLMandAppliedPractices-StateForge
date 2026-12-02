import json
import tempfile
import unittest
from pathlib import Path

from ticket_router.cli import main
from ticket_router.reports import sla_breaches
from ticket_router.routing import route_tickets


class TicketRoutingTests(unittest.TestCase):
    def test_region_selects_queue_and_sla_sets_due_time(self):
        tickets = [{"ticket_id": "t1", "customer_id": "c1", "category": "billing", "severity": "P1", "opened_at": "2026-12-01T08:00:00Z"}]
        customers = [{"customer_id": "c1", "region": "east"}]
        queues = [
            {"queue_id": "west", "categories": ["billing"], "regions": ["west"], "rank": 1, "sla_hours": 1},
            {"queue_id": "east", "categories": ["billing"], "regions": ["east"], "rank": 5, "sla_hours": 36},
        ]
        row = route_tickets(tickets, customers, queues)[0]
        self.assertEqual(row["queue_id"], "east")
        self.assertEqual(row["priority"], 1)
        self.assertEqual(row["due_at"], "2026-12-02T20:00:00Z")

    def test_lowest_rank_wins_and_input_order_is_preserved(self):
        tickets = [
            {"ticket_id": "t2", "customer_id": "c1", "category": "billing", "severity": "P4", "opened_at": "2026-12-01T00:30:00Z"},
            {"ticket_id": "t1", "customer_id": "c1", "category": "billing", "severity": "P2", "opened_at": "2026-12-01T00:00:00Z"},
        ]
        customers = [{"customer_id": "c1", "region": "west"}]
        queues = [
            {"queue_id": "high", "categories": ["billing"], "regions": ["west"], "rank": 9, "sla_hours": 12},
            {"queue_id": "low", "categories": ["billing", "refunds"], "regions": ["west", "east"], "rank": 2, "sla_hours": 1},
        ]
        rows = route_tickets(tickets, customers, queues)
        self.assertEqual([row["ticket_id"] for row in rows], ["t2", "t1"])
        self.assertEqual([row["queue_id"] for row in rows], ["low", "low"])
        self.assertEqual([row["priority"] for row in rows], [4, 2])
        self.assertEqual(rows[0]["due_at"], "2026-12-01T01:30:00Z")

    def test_no_eligible_queue_raises(self):
        tickets = [{"ticket_id": "t1", "customer_id": "c1", "category": "legal", "severity": "P1", "opened_at": "2026-12-01T08:00:00Z"}]
        customers = [{"customer_id": "c1", "region": "west"}]
        queues = [{"queue_id": "billing", "categories": ["billing"], "regions": ["west"], "rank": 1, "sla_hours": 4}]
        with self.assertRaises(ValueError):
            route_tickets(tickets, customers, queues)

    def test_region_category_mismatch_raises(self):
        tickets = [{"ticket_id": "t1", "customer_id": "c1", "category": "billing", "severity": "P1", "opened_at": "2026-12-01T08:00:00Z"}]
        customers = [{"customer_id": "c1", "region": "east"}]
        queues = [{"queue_id": "billing", "categories": ["billing"], "regions": ["west"], "rank": 1, "sla_hours": 4}]
        with self.assertRaises(ValueError):
            route_tickets(tickets, customers, queues)


class CliTests(unittest.TestCase):
    def test_writes_assignments_json_and_creates_output_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "tickets.json").write_text(json.dumps({"tickets": [
                {"ticket_id": "t1", "customer_id": "c1", "category": "billing", "severity": "P3", "opened_at": "2026-12-01T08:00:00Z"},
            ]}), encoding="utf-8")
            (tmp / "customers.json").write_text(json.dumps({"customers": [{"customer_id": "c1", "region": "east"}]}), encoding="utf-8")
            (tmp / "queues.json").write_text(json.dumps({"queues": [
                {"queue_id": "east", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 2},
            ]}), encoding="utf-8")
            output_dir = tmp / "nested" / "build"
            code = main([
                "--tickets", str(tmp / "tickets.json"),
                "--customers", str(tmp / "customers.json"),
                "--queues", str(tmp / "queues.json"),
                "--output-dir", str(output_dir),
                "--as-of", "2026-12-01T00:00:00Z",
            ])
            self.assertEqual(code, 0)
            rows = json.loads((output_dir / "assignments.json").read_text(encoding="utf-8"))
            self.assertEqual(rows, [{
                "ticket_id": "t1",
                "customer_id": "c1",
                "category": "billing",
                "queue_id": "east",
                "priority": 3,
                "opened_at": "2026-12-01T08:00:00Z",
                "due_at": "2026-12-01T10:00:00Z",
            }])
            breaches = json.loads((output_dir / "sla_breaches.json").read_text(encoding="utf-8"))
            self.assertEqual(breaches, {})

    def test_as_of_is_required(self):
        with self.assertRaises(SystemExit) as caught:
            main(["--tickets", "t", "--customers", "c", "--queues", "q", "--output-dir", "o"])
        self.assertEqual(caught.exception.code, 2)

    def test_bad_as_of_writes_no_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "tickets.json").write_text(json.dumps({"tickets": [
                {"ticket_id": "t1", "customer_id": "c1", "category": "billing", "severity": "P1", "opened_at": "2026-12-01T08:00:00Z"},
            ]}), encoding="utf-8")
            (tmp / "customers.json").write_text(json.dumps({"customers": [{"customer_id": "c1", "region": "east"}]}), encoding="utf-8")
            (tmp / "queues.json").write_text(json.dumps({"queues": [
                {"queue_id": "east", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 2},
            ]}), encoding="utf-8")
            output_dir = tmp / "build"
            with self.assertRaises(SystemExit) as caught:
                main([
                    "--tickets", str(tmp / "tickets.json"),
                    "--customers", str(tmp / "customers.json"),
                    "--queues", str(tmp / "queues.json"),
                    "--output-dir", str(output_dir),
                    "--as-of", "not-a-time",
                ])
            self.assertEqual(caught.exception.code, 2)
            self.assertFalse(output_dir.exists())


class SlaBreachTests(unittest.TestCase):
    ROWS = [
        {"ticket_id": "t1", "queue_id": "q-a", "due_at": "2026-12-01T01:00:00Z"},
        {"ticket_id": "t2", "queue_id": "q-b", "due_at": "2026-12-01T05:00:00Z"},
        {"ticket_id": "t3", "queue_id": "q-a", "due_at": "2026-12-01T00:30:00Z"},
        {"ticket_id": "t4", "queue_id": "q-b", "due_at": "2026-12-01T09:00:00Z"},
    ]

    def test_groups_overdue_tickets_by_queue_in_assignment_order(self):
        self.assertEqual(sla_breaches(self.ROWS, "2026-12-01T06:00:00Z"), {
            "q-a": {"overdue_count": 2, "ticket_ids": ["t1", "t3"]},
            "q-b": {"overdue_count": 1, "ticket_ids": ["t2"]},
        })

    def test_due_exactly_at_as_of_is_not_overdue(self):
        rows = [{"ticket_id": "t1", "queue_id": "q-a", "due_at": "2026-12-01T06:00:00Z"}]
        self.assertEqual(sla_breaches(rows, "2026-12-01T06:00:00Z"), {})

    def test_empty_object_when_nothing_is_overdue(self):
        self.assertEqual(sla_breaches(self.ROWS, "2026-11-30T00:00:00Z"), {})
        self.assertEqual(sla_breaches([], "2026-12-01T06:00:00Z"), {})


if __name__ == "__main__":
    unittest.main()
