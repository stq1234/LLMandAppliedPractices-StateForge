import unittest

from ticket_router.routing import route_tickets
from ticket_router.writer import ASSIGNMENT_COLUMNS


TICKET = {
    "ticket_id": "t1",
    "customer_id": "c1",
    "service_contract_id": "k1",
    "category": "billing",
    "severity": "P1",
    "opened_at": "2026-12-01T08:00:00Z",
}
CUSTOMERS = [{"customer_id": "c1", "region": "east"}]
QUEUES = [
    {"queue_id": "west", "categories": ["billing"], "regions": ["west"], "rank": 1, "sla_hours": 1},
    {"queue_id": "east", "categories": ["billing"], "regions": ["east"], "rank": 5, "sla_hours": 36},
]


class TicketRoutingTests(unittest.TestCase):
    def test_region_selects_queue_and_sla_sets_due_time(self):
        contracts = [{"contract_id": "k1", "routes": {}}]
        row = route_tickets([TICKET], CUSTOMERS, QUEUES, contracts)[0]
        self.assertEqual(row["queue_id"], "east")
        self.assertEqual(row["priority"], 1)
        self.assertEqual(row["routed_by"], "queue")
        self.assertEqual(row["due_at"], "2026-12-02T20:00:00Z")

    def test_contract_route_overrides_queue_and_bypasses_region(self):
        contracts = [{"contract_id": "k1", "routes": {"billing": {"queue_id": "vip", "sla_hours": 2}}}]
        row = route_tickets([TICKET], CUSTOMERS, QUEUES, contracts)[0]
        self.assertEqual(row["queue_id"], "vip")
        self.assertEqual(row["routed_by"], "contract")
        self.assertEqual(row["service_contract_id"], "k1")
        self.assertEqual(row["due_at"], "2026-12-01T10:00:00Z")

    def test_contract_without_route_falls_back_to_queue_selection(self):
        contracts = [{"contract_id": "k1", "routes": {"refunds": {"queue_id": "vip", "sla_hours": 2}}}]
        row = route_tickets([TICKET], CUSTOMERS, QUEUES, contracts)[0]
        self.assertEqual(row["queue_id"], "east")
        self.assertEqual(row["routed_by"], "queue")

    def test_unknown_contract_fails(self):
        with self.assertRaises(ValueError):
            route_tickets([TICKET], CUSTOMERS, QUEUES, [])

    def test_assignment_columns(self):
        self.assertEqual(
            ASSIGNMENT_COLUMNS,
            [
                "ticket_id",
                "customer_id",
                "service_contract_id",
                "category",
                "queue_id",
                "priority",
                "routed_by",
                "opened_at",
                "due_at",
            ],
        )


if __name__ == "__main__":
    unittest.main()
