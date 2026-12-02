import json
import tempfile
import unittest
from pathlib import Path

from ticket_router.cli import main
from ticket_router.routing import find_sla_breaches, route_tickets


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
            {"ticket_id": "t2", "customer_id": "c1", "category": "billing", "severity": "P3", "opened_at": "2026-12-01T00:00:00Z"},
            {"ticket_id": "t1", "customer_id": "c1", "category": "billing", "severity": "P1", "opened_at": "2026-12-01T00:00:00Z"},
        ]
        customers = [{"customer_id": "c1", "region": "east"}]
        queues = [
            {"queue_id": "high", "categories": ["billing"], "regions": ["east"], "rank": 50, "sla_hours": 10},
            {"queue_id": "low", "categories": ["billing"], "regions": ["east"], "rank": 2, "sla_hours": 4},
        ]
        rows = route_tickets(tickets, customers, queues)
        self.assertEqual([row["ticket_id"] for row in rows], ["t2", "t1"])
        self.assertEqual([row["queue_id"] for row in rows], ["low", "low"])
        self.assertEqual([row["priority"] for row in rows], [3, 1])

    def test_category_and_region_must_both_match(self):
        tickets = [{"ticket_id": "t1", "customer_id": "c1", "category": "refunds", "severity": "P2", "opened_at": "2026-12-01T00:00:00Z"}]
        customers = [{"customer_id": "c1", "region": "east"}]
        queues = [
            {"queue_id": "wrong-category", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 1},
            {"queue_id": "wrong-region", "categories": ["refunds"], "regions": ["west"], "rank": 1, "sla_hours": 1},
        ]
        with self.assertRaises(ValueError):
            route_tickets(tickets, customers, queues)

    def test_all_severities_map_to_numeric_priority(self):
        tickets = [
            {"ticket_id": "t{}".format(index), "customer_id": "c1", "category": "billing", "severity": severity, "opened_at": "2026-12-01T00:00:00Z"}
            for index, severity in enumerate(["P1", "P2", "P3", "P4"], start=1)
        ]
        customers = [{"customer_id": "c1", "region": "east"}]
        queues = [{"queue_id": "q", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 1}]
        self.assertEqual([row["priority"] for row in route_tickets(tickets, customers, queues)], [1, 2, 3, 4])


class CliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def _write(self, name, payload):
        path = self.root / name
        path.write_text(json.dumps(payload), encoding="utf-8")
        return str(path)

    def test_writes_assignments_and_creates_output_dir(self):
        tickets = self._write("tickets.json", {"tickets": [
            {"ticket_id": "t1", "customer_id": "c1", "category": "billing", "severity": "P2", "opened_at": "2026-12-01T08:00:00Z"},
        ]})
        customers = self._write("customers.json", {"customers": [{"customer_id": "c1", "region": "east"}]})
        queues = self._write("queues.json", {"queues": [
            {"queue_id": "q", "categories": ["billing"], "regions": ["east"], "rank": 7, "sla_hours": 3},
        ]})
        output_dir = self.root / "nested" / "out"
        self.assertEqual(main(["--tickets", tickets, "--customers", customers, "--queues", queues, "--output-dir", str(output_dir), "--as-of", "2026-12-01T09:00:00Z"]), 0)
        rows = json.loads((output_dir / "assignments.json").read_text(encoding="utf-8"))
        self.assertEqual(rows, [{
            "ticket_id": "t1",
            "customer_id": "c1",
            "category": "billing",
            "queue_id": "q",
            "priority": 2,
            "opened_at": "2026-12-01T08:00:00Z",
            "due_at": "2026-12-01T11:00:00Z",
        }])
        breaches = json.loads((output_dir / "sla_breaches.json").read_text(encoding="utf-8"))
        self.assertEqual(breaches, {})

    def test_unroutable_ticket_exits_nonzero_without_output(self):
        tickets = self._write("tickets.json", {"tickets": [
            {"ticket_id": "t1", "customer_id": "c1", "category": "billing", "severity": "P1", "opened_at": "2026-12-01T08:00:00Z"},
        ]})
        customers = self._write("customers.json", {"customers": [{"customer_id": "c1", "region": "east"}]})
        queues = self._write("queues.json", {"queues": [
            {"queue_id": "q", "categories": ["billing"], "regions": ["west"], "rank": 1, "sla_hours": 3},
        ]})
        output_dir = self.root / "out"
        with self.assertRaises(SystemExit) as raised:
            main(["--tickets", tickets, "--customers", customers, "--queues", queues, "--output-dir", str(output_dir), "--as-of", "2026-12-01T09:00:00Z"])
        self.assertEqual(raised.exception.code, 2)
        self.assertFalse((output_dir / "assignments.json").exists())

    def test_as_of_is_required(self):
        tickets = self._write("tickets.json", {"tickets": []})
        customers = self._write("customers.json", {"customers": []})
        queues = self._write("queues.json", {"queues": []})
        with self.assertRaises(SystemExit) as raised:
            main(["--tickets", tickets, "--customers", customers, "--queues", queues, "--output-dir", str(self.root / "out")])
        self.assertEqual(raised.exception.code, 2)

    def test_writes_sla_breaches_grouped_by_queue(self):
        tickets = self._write("tickets.json", {"tickets": [
            {"ticket_id": "t1", "customer_id": "c1", "category": "billing", "severity": "P1", "opened_at": "2026-12-01T00:00:00Z"},
            {"ticket_id": "t2", "customer_id": "c1", "category": "refunds", "severity": "P2", "opened_at": "2026-12-01T00:00:00Z"},
            {"ticket_id": "t3", "customer_id": "c1", "category": "billing", "severity": "P4", "opened_at": "2026-12-01T00:10:00Z"},
            {"ticket_id": "t4", "customer_id": "c1", "category": "returns", "severity": "P3", "opened_at": "2026-12-01T00:00:00Z"},
        ]})
        customers = self._write("customers.json", {"customers": [{"customer_id": "c1", "region": "east"}]})
        queues = self._write("queues.json", {"queues": [
            {"queue_id": "slow", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 1},
            {"queue_id": "fast", "categories": ["refunds"], "regions": ["east"], "rank": 1, "sla_hours": 1},
            {"queue_id": "slowest", "categories": ["returns"], "regions": ["east"], "rank": 1, "sla_hours": 100},
        ]})
        output_dir = self.root / "out"
        self.assertEqual(main(["--tickets", tickets, "--customers", customers, "--queues", queues, "--output-dir", str(output_dir), "--as-of", "2026-12-01T01:30:00Z"]), 0)
        rows = json.loads((output_dir / "assignments.json").read_text(encoding="utf-8"))
        self.assertEqual([row["ticket_id"] for row in rows], ["t1", "t2", "t3", "t4"])
        breaches = json.loads((output_dir / "sla_breaches.json").read_text(encoding="utf-8"))
        self.assertEqual(breaches, {
            "slow": {"overdue_count": 2, "ticket_ids": ["t1", "t3"]},
            "fast": {"overdue_count": 1, "ticket_ids": ["t2"]},
        })

    def test_due_at_equal_to_as_of_is_not_overdue(self):
        rows = [{
            "ticket_id": "t1", "customer_id": "c1", "category": "billing",
            "queue_id": "q", "priority": 1,
            "opened_at": "2026-12-01T08:00:00Z", "due_at": "2026-12-01T09:00:00Z",
        }]
        self.assertEqual(find_sla_breaches(rows, "2026-12-01T09:00:00Z"), {})
        self.assertEqual(find_sla_breaches(rows, "2026-12-01T09:00:01Z"), {
            "q": {"overdue_count": 1, "ticket_ids": ["t1"]},
        })


if __name__ == "__main__":
    unittest.main()
