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
                        "--output-dir", str(output_dir),
                    ])

            self.assertEqual(raised.exception.code, 2)
            self.assertIn("no eligible queue", stderr.getvalue())
            self.assertFalse((output_dir / "assignments.json").exists())


if __name__ == "__main__":
    unittest.main()
