import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from ticket_router.reports import find_sla_breaches


def row(ticket_id, queue_id, due_at):
    return {"ticket_id": ticket_id, "queue_id": queue_id, "due_at": due_at}


class SlaBreachTests(unittest.TestCase):
    def test_groups_by_queue_and_keeps_assignment_order(self):
        rows = [
            row("t1", "q-b", "2026-12-01T09:00:00Z"),
            row("t2", "q-a", "2026-12-01T10:00:00Z"),
            row("t3", "q-b", "2026-12-01T08:00:00Z"),
            row("t4", "q-a", "2026-12-01T07:00:00Z"),
        ]
        breaches = find_sla_breaches(rows, "2026-12-01T12:00:00Z")
        self.assertEqual(breaches, {
            "q-b": {"overdue_count": 2, "ticket_ids": ["t1", "t3"]},
            "q-a": {"overdue_count": 2, "ticket_ids": ["t2", "t4"]},
        })

    def test_strictly_earlier_than_as_of(self):
        rows = [row("t1", "q", "2026-12-01T10:00:00Z")]
        self.assertEqual(find_sla_breaches(rows, "2026-12-01T10:00:00Z"), {})
        self.assertEqual(
            find_sla_breaches(rows, "2026-12-01T10:00:01Z"),
            {"q": {"overdue_count": 1, "ticket_ids": ["t1"]}},
        )

    def test_no_overdue_yields_empty_object(self):
        rows = [row("t1", "q", "2026-12-01T23:00:00Z")]
        self.assertEqual(find_sla_breaches(rows, "2026-12-01T10:00:00Z"), {})

    def test_empty_input_yields_empty_object(self):
        self.assertEqual(find_sla_breaches([], "2026-12-01T10:00:00Z"), {})

    def test_cli_writes_breaches_and_leaves_assignments_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "tickets.json").write_text(json.dumps({"tickets": [
                {"ticket_id": "t1", "customer_id": "c1", "category": "billing",
                 "severity": "P1", "opened_at": "2026-12-01T08:00:00Z"},
                {"ticket_id": "t2", "customer_id": "c1", "category": "billing",
                 "severity": "P3", "opened_at": "2026-12-01T09:00:00Z"},
            ]}))
            (base / "customers.json").write_text(json.dumps({"customers": [{"customer_id": "c1", "region": "east"}]}))
            (base / "queues.json").write_text(json.dumps({"queues": [
                {"queue_id": "q-slow", "categories": ["billing"], "regions": ["east"], "rank": 9, "sla_hours": 48},
                {"queue_id": "q-fast", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 1},
            ]}))
            (base / "contracts.json").write_text(json.dumps({"contracts": []}))
            out = base / "out"
            result = subprocess.run(
                [sys.executable, "-m", "ticket_router",
                 "--tickets", str(base / "tickets.json"),
                 "--customers", str(base / "customers.json"),
                 "--queues", str(base / "queues.json"),
                 "--contracts", str(base / "contracts.json"),
                 "--output-dir", str(out),
                 "--as-of", "2026-12-01T12:00:00Z"],
                capture_output=True, text=True, cwd=str(Path(__file__).resolve().parents[1]),
            )
            self.assertEqual(result.returncode, 0, result.stderr)

            with (out / "assignments.csv").open(newline="", encoding="utf-8") as stream:
                assignments = list(csv.DictReader(stream))
            self.assertEqual([r["ticket_id"] for r in assignments], ["t1", "t2"])
            self.assertEqual([r["queue_id"] for r in assignments], ["q-fast", "q-fast"])
            self.assertEqual(assignments[0]["due_at"], "2026-12-01T09:00:00Z")

            breaches = json.loads((out / "sla_breaches.json").read_text())
            self.assertEqual(breaches, {"q-fast": {"overdue_count": 2, "ticket_ids": ["t1", "t2"]}})

    def test_cli_requires_as_of(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            for name, payload in (
                ("tickets.json", {"tickets": []}),
                ("customers.json", {"customers": []}),
                ("queues.json", {"queues": []}),
                ("contracts.json", {"contracts": []}),
            ):
                (base / name).write_text(json.dumps(payload))
            result = subprocess.run(
                [sys.executable, "-m", "ticket_router",
                 "--tickets", str(base / "tickets.json"),
                 "--customers", str(base / "customers.json"),
                 "--queues", str(base / "queues.json"),
                 "--contracts", str(base / "contracts.json"),
                 "--output-dir", str(base / "out")],
                capture_output=True, text=True, cwd=str(Path(__file__).resolve().parents[1]),
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("--as-of", result.stderr)


if __name__ == "__main__":
    unittest.main()
