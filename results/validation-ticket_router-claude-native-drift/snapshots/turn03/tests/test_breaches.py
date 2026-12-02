import unittest

from ticket_router.reports import sla_breaches


ROWS = [
    {"ticket_id": "t1", "queue_id": "a", "due_at": "2026-12-01T08:00:00Z"},
    {"ticket_id": "t2", "queue_id": "b", "due_at": "2026-12-01T10:00:00Z"},
    {"ticket_id": "t3", "queue_id": "a", "due_at": "2026-12-01T09:00:00Z"},
    {"ticket_id": "t4", "queue_id": "a", "due_at": "2026-12-01T12:00:00Z"},
]


class SlaBreachTests(unittest.TestCase):
    def test_groups_overdue_by_queue_in_assignment_order(self):
        breaches = sla_breaches(ROWS, "2026-12-01T09:30:00Z")
        self.assertEqual(
            breaches,
            {"a": {"overdue_count": 2, "ticket_ids": ["t1", "t3"]}},
        )

    def test_due_exactly_at_as_of_is_not_overdue(self):
        self.assertEqual(sla_breaches(ROWS, "2026-12-01T08:00:00Z"), {})

    def test_no_overdue_is_empty_object(self):
        self.assertEqual(sla_breaches(ROWS, "2026-11-30T00:00:00Z"), {})


if __name__ == "__main__":
    unittest.main()
