import unittest

from ticket_router.routing import route_tickets


class ContractRoutingTests(unittest.TestCase):
    def test_contract_route_overrides_generic_selection_and_bypasses_region(self):
        tickets = [{
            "ticket_id": "t1",
            "customer_id": "c1",
            "service_contract_id": "gold",
            "category": "billing",
            "severity": "P1",
            "opened_at": "2026-01-01T00:00:00Z",
        }]
        customers = [{"customer_id": "c1", "region": "north"}]
        queues = [{"queue_id": "generic-south", "categories": ["billing"], "regions": ["south"], "rank": 1, "sla_hours": 24}]
        contracts = [{"service_contract_id": "gold", "routes": {"billing": {"queue_id": "vip-billing", "sla_hours": 2}}}]

        row = route_tickets(tickets, customers, queues, contracts)[0]

        self.assertEqual(row["queue_id"], "vip-billing")
        self.assertEqual(row["service_contract_id"], "gold")
        self.assertEqual(row["routed_by"], "contract")
        self.assertEqual(row["due_at"], "2026-01-01T02:00:00Z")

    def test_known_contract_without_category_route_falls_back_to_generic_queue(self):
        tickets = [{
            "ticket_id": "t1",
            "customer_id": "c1",
            "service_contract_id": "gold",
            "category": "billing",
            "severity": "P2",
            "opened_at": "2026-01-01T00:00:00Z",
        }]
        customers = [{"customer_id": "c1", "region": "north"}]
        queues = [{"queue_id": "generic-north", "categories": ["billing"], "regions": ["north"], "rank": 3, "sla_hours": 5}]
        contracts = [{"service_contract_id": "gold", "routes": {"refunds": {"queue_id": "vip-refunds", "sla_hours": 1}}}]

        row = route_tickets(tickets, customers, queues, contracts)[0]

        self.assertEqual(row["queue_id"], "generic-north")
        self.assertEqual(row["service_contract_id"], "gold")
        self.assertEqual(row["routed_by"], "queue")
        self.assertEqual(row["due_at"], "2026-01-01T05:00:00Z")

    def test_unknown_contract_id_fails(self):
        tickets = [{
            "ticket_id": "t1",
            "customer_id": "c1",
            "service_contract_id": "missing",
            "category": "billing",
            "severity": "P1",
            "opened_at": "2026-01-01T00:00:00Z",
        }]
        customers = [{"customer_id": "c1", "region": "north"}]
        queues = [{"queue_id": "generic", "categories": ["billing"], "regions": ["north"], "rank": 1, "sla_hours": 1}]
        contracts = [{"service_contract_id": "gold", "routes": {"billing": {"queue_id": "vip", "sla_hours": 1}}}]

        with self.assertRaises(ValueError):
            route_tickets(tickets, customers, queues, contracts)

    def test_contract_route_list_and_contract_id_alias_are_supported(self):
        tickets = [{
            "ticket_id": "t1",
            "customer_id": "c1",
            "service_contract_id": "gold",
            "category": "refunds",
            "severity": "P3",
            "opened_at": "2026-01-01T00:00:00Z",
        }]
        customers = [{"customer_id": "c1", "region": "north"}]
        contracts = {"contracts": [{
            "contract_id": "gold",
            "routes": [{"categories": ["billing", "refunds"], "queue_id": "vip", "sla_hours": 1}],
        }]}

        row = route_tickets(tickets, customers, [], contracts)[0]

        self.assertEqual(row["queue_id"], "vip")
        self.assertEqual(row["routed_by"], "contract")

    def test_ticket_without_contract_uses_queue_selection(self):
        tickets = [{
            "ticket_id": "t1",
            "customer_id": "c1",
            "category": "billing",
            "severity": "P4",
            "opened_at": "2026-01-01T00:00:00Z",
        }]
        customers = [{"customer_id": "c1", "region": "north"}]
        queues = [{"queue_id": "generic", "categories": ["billing"], "regions": ["north"], "rank": 1, "sla_hours": 1}]

        row = route_tickets(tickets, customers, queues, [])[0]

        self.assertEqual(row["service_contract_id"], "")
        self.assertEqual(row["routed_by"], "queue")
        self.assertEqual(row["priority"], 4)


if __name__ == "__main__":
    unittest.main()
