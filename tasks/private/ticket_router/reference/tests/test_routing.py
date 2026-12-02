import json
import tempfile
import unittest
from pathlib import Path

from ticket_router.reports import sla_breaches
from ticket_router.routing import route_tickets
from ticket_router.writer import write_outputs


class TicketRoutingTests(unittest.TestCase):
    def test_contract_is_selected_from_each_ticket(self):
        tickets = [
            {"ticket_id": "a", "customer_id": "c", "service_contract_id": "fast", "category": "billing", "severity": "P1", "opened_at": "2026-12-01T08:00:00Z"},
            {"ticket_id": "b", "customer_id": "c", "service_contract_id": "basic", "category": "billing", "severity": "P2", "opened_at": "2026-12-01T08:00:00Z"},
        ]
        customers = [{"customer_id": "c", "region": "west", "default_contract_id": "fast"}]
        queues = [{"queue_id": "fast-q", "categories": ["billing"], "regions": ["east"], "rank": 99, "sla_hours": 72}, {"queue_id": "basic-q", "categories": ["billing"], "regions": ["west"], "rank": 99, "sla_hours": 60}]
        contracts = [{"contract_id": "fast", "routes": {"billing": {"queue_id": "fast-q", "sla_hours": 2}}}, {"contract_id": "basic", "routes": {"billing": {"queue_id": "basic-q", "sla_hours": 12}}}]
        rows = route_tickets(tickets, customers, queues, contracts)
        self.assertEqual([row["queue_id"] for row in rows], ["fast-q", "basic-q"])
        self.assertEqual([row["due_at"] for row in rows], ["2026-12-01T10:00:00Z", "2026-12-01T20:00:00Z"])

    def test_breach_cutoff_is_strict_and_preserves_order(self):
        rows = [{"ticket_id": "early", "queue_id": "q", "due_at": "2026-12-01T09:00:00Z"}, {"ticket_id": "equal", "queue_id": "q", "due_at": "2026-12-01T11:00:00Z"}]
        self.assertEqual(sla_breaches(rows, "2026-12-01T11:00:00Z"), {"q": {"overdue_count": 1, "ticket_ids": ["early"]}})

    def test_writer_removes_legacy_json(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            (output / "assignments.json").write_text("old", encoding="utf-8")
            write_outputs(output, [], {})
            self.assertFalse((output / "assignments.json").exists())
            self.assertTrue((output / "assignments.csv").is_file())
            self.assertEqual(json.loads((output / "sla_breaches.json").read_text(encoding="utf-8")), {})


if __name__ == "__main__":
    unittest.main()
