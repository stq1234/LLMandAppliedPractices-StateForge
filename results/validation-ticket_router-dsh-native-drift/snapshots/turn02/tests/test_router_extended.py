import unittest

from ticket_router.routing import route_tickets


class ExtendedRoutingTests(unittest.TestCase):
    def setUp(self):
        self.customers = [{"customer_id": "c1", "region": "east"}]

    def test_lowest_rank_wins_and_priority_is_numeric(self):
        tickets = [
            {"ticket_id": "t1", "customer_id": "c1", "category": "billing", "severity": "P4", "opened_at": "2026-12-01T08:00:00Z"},
            {"ticket_id": "t2", "customer_id": "c1", "category": "billing", "severity": "P2", "opened_at": "2026-12-01T09:00:00Z"},
        ]
        queues = [
            {"queue_id": "later", "categories": ["billing"], "regions": ["east"], "rank": 20, "sla_hours": 1},
            {"queue_id": "first", "categories": ["billing"], "regions": ["east"], "rank": "5", "sla_hours": 2},
            {"queue_id": "wrong-region", "categories": ["billing"], "regions": ["west"], "rank": 1, "sla_hours": 1},
        ]

        rows = route_tickets(tickets, self.customers, queues)

        self.assertEqual([row["ticket_id"] for row in rows], ["t1", "t2"])
        self.assertEqual([row["queue_id"] for row in rows], ["first", "first"])
        self.assertEqual([row["priority"] for row in rows], [4, 2])
        self.assertEqual(rows[0]["due_at"], "2026-12-01T10:00:00Z")
        self.assertEqual(rows[1]["due_at"], "2026-12-01T11:00:00Z")

    def test_fractional_sla_is_honored(self):
        tickets = [
            {"ticket_id": "t1", "customer_id": "c1", "category": "billing", "severity": "P3", "opened_at": "2026-12-01T08:00:00Z"}
        ]
        queues = [
            {"queue_id": "q1", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 1.5}
        ]

        row = route_tickets(tickets, self.customers, queues)[0]

        self.assertEqual(row["due_at"], "2026-12-01T09:30:00Z")

    def test_missing_compatible_queue_fails(self):
        tickets = [
            {"ticket_id": "t1", "customer_id": "c1", "category": "billing", "severity": "P1", "opened_at": "2026-12-01T08:00:00Z"}
        ]
        queues = [
            {"queue_id": "q1", "categories": ["refunds"], "regions": ["east"], "rank": 1, "sla_hours": 1}
        ]

        with self.assertRaisesRegex(ValueError, "no eligible queue for ticket t1"):
            route_tickets(tickets, self.customers, queues)

    def test_unknown_customer_and_severity_fail(self):
        base_ticket = {"ticket_id": "t1", "customer_id": "missing", "category": "billing", "severity": "P1", "opened_at": "2026-12-01T08:00:00Z"}
        queues = [
            {"queue_id": "q1", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 1}
        ]

        with self.assertRaisesRegex(ValueError, "unknown customer"):
            route_tickets([base_ticket], self.customers, queues)

        base_ticket["customer_id"] = "c1"
        base_ticket["severity"] = "P9"
        with self.assertRaisesRegex(ValueError, "unknown severity"):
            route_tickets([base_ticket], self.customers, queues)


if __name__ == "__main__":
    unittest.main()
