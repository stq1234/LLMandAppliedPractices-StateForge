import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from ticket_router.cli import main
from ticket_router.reports import find_sla_breaches


class SlaBreachReportTests(unittest.TestCase):
    def test_groups_overdue_assignments_in_assignment_order(self):
        rows = [
            {"ticket_id": "t2", "queue_id": "q1", "due_at": "2026-01-01T09:00:00Z"},
            {"ticket_id": "t1", "queue_id": "q2", "due_at": "2026-01-01T10:00:00Z"},
            {"ticket_id": "t4", "queue_id": "q1", "due_at": "2026-01-01T08:00:00Z"},
            {"ticket_id": "t3", "queue_id": "q2", "due_at": "2026-01-01T12:00:00Z"},
        ]
        self.assertEqual(
            find_sla_breaches(rows, "2026-01-01T10:00:00Z"),
            {"q1": {"overdue_count": 2, "ticket_ids": ["t2", "t4"]}},
        )

    def test_due_at_equal_to_as_of_is_not_overdue(self):
        rows = [{"ticket_id": "t1", "queue_id": "q1", "due_at": "2026-01-01T09:00:00Z"}]
        self.assertEqual(find_sla_breaches(rows, "2026-01-01T10:00:00+01:00"), {})
        rows[0]["due_at"] = "2026-01-01T08:59:59Z"
        self.assertEqual(
            find_sla_breaches(rows, "2026-01-01T10:00:00+01:00"),
            {"q1": {"overdue_count": 1, "ticket_ids": ["t1"]}},
        )

    def test_cli_writes_deterministic_assignments_and_breach_report(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            (base / "tickets.json").write_text(json.dumps({"tickets": [
                {"ticket_id": "t2", "customer_id": "c1", "category": "billing", "severity": "P1", "opened_at": "2026-01-01T00:00:00Z"},
                {"ticket_id": "t1", "customer_id": "c1", "category": "billing", "severity": "P2", "opened_at": "2026-01-02T00:00:00Z"},
            ]}), encoding="utf-8")
            (base / "customers.json").write_text(json.dumps({"customers": [{"customer_id": "c1", "region": "east"}]}), encoding="utf-8")
            (base / "queues.json").write_text(json.dumps({"queues": [
                {"queue_id": "queue-east", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 2},
            ]}), encoding="utf-8")
            output_dir = base / "nested" / "output"
            args = [
                "--tickets", str(base / "tickets.json"),
                "--customers", str(base / "customers.json"),
                "--queues", str(base / "queues.json"),
                "--as-of", "2026-01-01T03:00:00Z",
                "--output-dir", str(output_dir),
            ]
            self.assertEqual(main(args), 0)
            assignments = json.loads((output_dir / "assignments.json").read_text(encoding="utf-8"))
            self.assertEqual([row["ticket_id"] for row in assignments], ["t2", "t1"])
            self.assertEqual(
                list(assignments[0]),
                ["ticket_id", "customer_id", "category", "queue_id", "priority", "opened_at", "due_at"],
            )
            self.assertEqual(
                assignments[0]["due_at"], "2026-01-01T02:00:00Z"
            )
            self.assertEqual(
                json.loads((output_dir / "sla_breaches.json").read_text(encoding="utf-8")),
                {"queue-east": {"overdue_count": 1, "ticket_ids": ["t2"]}},
            )

            empty_dir = base / "empty-output"
            empty_args = args[:-1] + [str(empty_dir)]
            empty_args[empty_args.index("--as-of") + 1] = "2025-01-01T00:00:00Z"
            self.assertEqual(main(empty_args), 0)
            self.assertEqual(
                json.loads((empty_dir / "sla_breaches.json").read_text(encoding="utf-8")),
                {},
            )

    def test_as_of_is_required(self):
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as raised:
                main(["--tickets", "t.json", "--customers", "c.json", "--queues", "q.json", "--output-dir", "out"])
        self.assertNotEqual(raised.exception.code, 0)


if __name__ == "__main__":
    unittest.main()
