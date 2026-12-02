import unittest

from ticket_router.routing import route_tickets


CUSTOMERS = [{"customer_id": "c-west", "region": "west"}]
QUEUES = [
    {"queue_id": "billing-west", "categories": ["billing"], "regions": ["west"], "rank": 1, "sla_hours": 24},
    {"queue_id": "billing-east", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 36},
]
CONTRACTS = [
    {
        "contract_id": "vip",
        "routes": {"billing": {"queue_id": "vip-billing", "sla_hours": 2}},
    }
]


def _ticket(**overrides):
    ticket = {
        "ticket_id": "t1",
        "customer_id": "c-west",
        "category": "billing",
        "severity": "P1",
        "opened_at": "2026-12-01T08:00:00Z",
    }
    ticket.update(overrides)
    return ticket


class ContractRoutingTests(unittest.TestCase):
    def test_contract_route_overrides_queue_and_bypasses_region(self):
        # vip-billing is not a queue at all and no queue matches the region.
        row = route_tickets([_ticket(service_contract_id="vip")], CUSTOMERS, [], CONTRACTS)[0]
        self.assertEqual(row["queue_id"], "vip-billing")
        self.assertEqual(row["routed_by"], "contract")
        self.assertEqual(row["service_contract_id"], "vip")
        self.assertEqual(row["due_at"], "2026-12-01T10:00:00Z")

    def test_contract_without_category_route_falls_back_to_queue(self):
        ticket = _ticket(service_contract_id="vip", category="returns")
        queues = [
            {"queue_id": "returns-west", "categories": ["returns"], "regions": ["west"], "rank": 3, "sla_hours": 8},
        ]
        row = route_tickets([ticket], CUSTOMERS, queues, CONTRACTS)[0]
        self.assertEqual(row["queue_id"], "returns-west")
        self.assertEqual(row["routed_by"], "queue")
        self.assertEqual(row["service_contract_id"], "vip")
        self.assertEqual(row["due_at"], "2026-12-01T16:00:00Z")

    def test_no_contract_uses_queue(self):
        row = route_tickets([_ticket()], CUSTOMERS, QUEUES, CONTRACTS)[0]
        self.assertEqual(row["queue_id"], "billing-west")
        self.assertEqual(row["routed_by"], "queue")
        self.assertIsNone(row["service_contract_id"])

    def test_unknown_contract_fails(self):
        with self.assertRaises(ValueError) as caught:
            route_tickets([_ticket(service_contract_id="nope")], CUSTOMERS, QUEUES, CONTRACTS)
        self.assertIn("nope", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
