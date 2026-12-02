import contextlib
import csv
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

    def test_cli_writes_csv_removes_stale_json_and_uses_contract_routes(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            (base / "tickets.json").write_text(json.dumps({"tickets": [
                {"ticket_id": "t2", "customer_id": "c-west", "category": "billing", "severity": "P1", "service_contract_id": "sc-gold", "opened_at": "2026-01-01T00:00:00Z"},
                {"ticket_id": "t1", "customer_id": "c-east", "category": "billing", "severity": "P2", "opened_at": "2026-01-02T00:00:00Z"},
            ]}), encoding="utf-8")
            (base / "customers.json").write_text(json.dumps({"customers": [
                {"customer_id": "c-west", "region": "west"},
                {"customer_id": "c-east", "region": "east"},
            ]}), encoding="utf-8")
            (base / "queues.json").write_text(json.dumps({"queues": [
                {"queue_id": "queue-east", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 2},
            ]}), encoding="utf-8")
            (base / "contracts.json").write_text(json.dumps({"contracts": [
                {"service_contract_id": "sc-gold", "routes": {"billing": {"queue_id": "vip-billing", "sla_hours": 0.5}}},
            ]}), encoding="utf-8")
            output_dir = base / "nested" / "output"
            output_dir.mkdir(parents=True)
            (output_dir / "assignments.json").write_text("stale\n", encoding="utf-8")
            args = [
                "--tickets", str(base / "tickets.json"),
                "--customers", str(base / "customers.json"),
                "--queues", str(base / "queues.json"),
                "--contracts", str(base / "contracts.json"),
                "--as-of", "2026-01-01T01:00:00Z",
                "--output-dir", str(output_dir),
            ]
            self.assertEqual(main(args), 0)
            self.assertFalse((output_dir / "assignments.json").exists())
            with (output_dir / "assignments.csv").open(encoding="utf-8", newline="") as stream:
                reader = csv.DictReader(stream)
                self.assertEqual(
                    reader.fieldnames,
                    ["ticket_id", "customer_id", "service_contract_id", "category", "queue_id", "priority", "routed_by", "opened_at", "due_at"],
                )
                assignments = list(reader)
            self.assertEqual(assignments, [
                {
                    "ticket_id": "t2",
                    "customer_id": "c-west",
                    "service_contract_id": "sc-gold",
                    "category": "billing",
                    "queue_id": "vip-billing",
                    "priority": "1",
                    "routed_by": "contract",
                    "opened_at": "2026-01-01T00:00:00Z",
                    "due_at": "2026-01-01T00:30:00Z",
                },
                {
                    "ticket_id": "t1",
                    "customer_id": "c-east",
                    "service_contract_id": "",
                    "category": "billing",
                    "queue_id": "queue-east",
                    "priority": "2",
                    "routed_by": "queue",
                    "opened_at": "2026-01-02T00:00:00Z",
                    "due_at": "2026-01-02T02:00:00Z",
                },
            ])
            self.assertEqual(
                json.loads((output_dir / "sla_breaches.json").read_text(encoding="utf-8")),
                {"vip-billing": {"overdue_count": 1, "ticket_ids": ["t2"]}},
            )

            empty_dir = base / "empty-output"
            empty_args = list(args)
            empty_args[empty_args.index("--as-of") + 1] = "2025-01-01T00:00:00Z"
            empty_args[empty_args.index("--output-dir") + 1] = str(empty_dir)
            self.assertEqual(main(empty_args), 0)
            self.assertEqual(
                json.loads((empty_dir / "sla_breaches.json").read_text(encoding="utf-8")),
                {},
            )
            self.assertFalse((empty_dir / "assignments.json").exists())

    def test_as_of_is_required(self):
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as raised:
                main(["--tickets", "t.json", "--customers", "c.json", "--queues", "q.json", "--output-dir", "out"])
        self.assertNotEqual(raised.exception.code, 0)


if __name__ == "__main__":
    unittest.main()
