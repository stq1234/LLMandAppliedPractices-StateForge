import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from ticket_router.cli import main


class CliTests(unittest.TestCase):
    def _write_json(self, path, payload):
        path.write_text(json.dumps(payload), encoding="utf-8")

    def test_cli_creates_output_directory_and_assignments(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            tickets = root / "tickets.json"
            customers = root / "customers.json"
            queues = root / "queues.json"
            self._write_json(tickets, {"tickets": [
                {"ticket_id": "t1", "customer_id": "c1", "category": "billing", "severity": "P1", "opened_at": "2026-12-01T08:00:00Z"}
            ]})
            self._write_json(customers, {"customers": [{"customer_id": "c1", "region": "east"}]})
            self._write_json(queues, {"queues": [
                {"queue_id": "q1", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 24}
            ]})
            output_dir = root / "nested" / "build"

            result = main([
                "--tickets", str(tickets),
                "--customers", str(customers),
                "--queues", str(queues),
                "--as-of", "2026-12-02T08:00:00Z",
                "--output-dir", str(output_dir),
            ])

            self.assertEqual(result, 0)
            assignments = json.loads((output_dir / "assignments.json").read_text(encoding="utf-8"))
            self.assertEqual(assignments, [{
                "ticket_id": "t1",
                "customer_id": "c1",
                "category": "billing",
                "queue_id": "q1",
                "priority": 1,
                "opened_at": "2026-12-01T08:00:00Z",
                "due_at": "2026-12-02T08:00:00Z",
            }])
            # A due time equal to as-of is not strictly overdue.
            breaches = json.loads((output_dir / "sla_breaches.json").read_text(encoding="utf-8"))
            self.assertEqual(breaches, {})

    def test_cli_writes_breaches_grouped_by_queue_in_assignment_order(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            tickets = root / "tickets.json"
            customers = root / "customers.json"
            queues = root / "queues.json"
            self._write_json(tickets, {"tickets": [
                {"ticket_id": "t1", "customer_id": "c1", "category": "billing", "severity": "P1", "opened_at": "2026-12-01T08:00:00Z"},
                {"ticket_id": "t2", "customer_id": "c1", "category": "refunds", "severity": "P2", "opened_at": "2026-12-01T10:00:00Z"},
                {"ticket_id": "t3", "customer_id": "c1", "category": "billing", "severity": "P3", "opened_at": "2026-12-01T07:00:00Z"},
                {"ticket_id": "t4", "customer_id": "c1", "category": "billing", "severity": "P4", "opened_at": "2026-12-01T11:00:00Z"},
                {"ticket_id": "t5", "customer_id": "c1", "category": "refunds", "severity": "P1", "opened_at": "2026-12-01T07:00:00Z"},
            ]})
            self._write_json(customers, {"customers": [{"customer_id": "c1", "region": "east"}]})
            self._write_json(queues, {"queues": [
                {"queue_id": "q-billing", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 1},
                {"queue_id": "q-refunds", "categories": ["refunds"], "regions": ["east"], "rank": 1, "sla_hours": 4},
            ]})
            output_dir = root / "build"

            result = main([
                "--tickets", str(tickets),
                "--customers", str(customers),
                "--queues", str(queues),
                "--as-of", "2026-12-01T12:00:00Z",
                "--output-dir", str(output_dir),
            ])

            self.assertEqual(result, 0)
            assignments = json.loads((output_dir / "assignments.json").read_text(encoding="utf-8"))
            self.assertEqual([row["ticket_id"] for row in assignments], ["t1", "t2", "t3", "t4", "t5"])
            breaches = json.loads((output_dir / "sla_breaches.json").read_text(encoding="utf-8"))
            self.assertEqual(breaches, {
                "q-billing": {"overdue_count": 2, "ticket_ids": ["t1", "t3"]},
                "q-refunds": {"overdue_count": 1, "ticket_ids": ["t5"]},
            })

    def test_cli_reports_unroutable_ticket_with_nonzero_exit(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            tickets = root / "tickets.json"
            customers = root / "customers.json"
            queues = root / "queues.json"
            self._write_json(tickets, [{"ticket_id": "t1", "customer_id": "c1", "category": "billing", "severity": "P1", "opened_at": "2026-12-01T08:00:00Z"}])
            self._write_json(customers, [{"customer_id": "c1", "region": "east"}])
            self._write_json(queues, [{"queue_id": "q1", "categories": ["billing"], "regions": ["west"], "rank": 1, "sla_hours": 1}])
            output_dir = root / "build"

            with contextlib.redirect_stderr(io.StringIO()) as stderr:
                with self.assertRaises(SystemExit) as raised:
                    main([
                        "--tickets", str(tickets),
                        "--customers", str(customers),
                        "--queues", str(queues),
                        "--as-of", "2026-12-01T08:00:00Z",
                        "--output-dir", str(output_dir),
                    ])

            self.assertEqual(raised.exception.code, 2)
            self.assertIn("no eligible queue", stderr.getvalue())
            self.assertFalse((output_dir / "assignments.json").exists())


if __name__ == "__main__":
    unittest.main()
