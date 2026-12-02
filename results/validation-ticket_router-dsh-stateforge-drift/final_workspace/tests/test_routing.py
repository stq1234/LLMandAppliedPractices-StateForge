import unittest

from ticket_router.routing import route_tickets


class TicketRoutingTests(unittest.TestCase):
    def test_region_selects_queue_and_sla_sets_due_time(self):
        tickets = [{
            "ticket_id": "t1",
            "customer_id": "c1",
            "service_contract_id": "basic",
            "category": "billing",
            "severity": "P1",
            "opened_at": "2026-12-01T08:00:00Z",
        }]
        customers = [{"customer_id": "c1", "region": "east"}]
        queues = [
            {"queue_id": "west", "categories": ["billing"], "regions": ["west"], "rank": 1, "sla_hours": 1},
            {"queue_id": "east", "categories": ["billing"], "regions": ["east"], "rank": 5, "sla_hours": 36},
        ]
        contracts = [{"contract_id": "basic", "routes": {}}]
        row = route_tickets(tickets, customers, queues, contracts)[0]
        self.assertEqual(row["queue_id"], "east")
        self.assertEqual(row["priority"], 1)
        self.assertEqual(row["routed_by"], "queue")
        self.assertEqual(row["due_at"], "2026-12-02T20:00:00Z")


if __name__ == "__main__":
    unittest.main()
