import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from ticket_router.reports import build_sla_breaches
from ticket_router.routing import route_tickets
from ticket_router.writer import ASSIGNMENT_COLUMNS

ROOT = Path(__file__).resolve().parents[1]

CUSTOMERS = [{"customer_id": "c1", "region": "east"}]
QUEUES = [
    {"queue_id": "fast", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 1},
    {"queue_id": "slow", "categories": ["refunds"], "regions": ["east"], "rank": 2, "sla_hours": 2},
]
TICKETS = [
    {"ticket_id": "t3", "customer_id": "c1", "service_contract_id": None, "category": "billing", "severity": "P1", "opened_at": "2026-12-01T00:00:00Z"},
    {"ticket_id": "t1", "customer_id": "c1", "service_contract_id": None, "category": "billing", "severity": "P2", "opened_at": "2026-12-01T00:30:00Z"},
    {"ticket_id": "t2", "customer_id": "c1", "service_contract_id": None, "category": "refunds", "severity": "P3", "opened_at": "2026-12-01T00:00:00Z"},
    {"ticket_id": "t4", "customer_id": "c1", "service_contract_id": None, "category": "billing", "severity": "P4", "opened_at": "2026-12-01T04:00:00Z"},
]


def run_cli(output_dir, as_of):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        paths = {}
        for name, payload in (("tickets", TICKETS), ("customers", CUSTOMERS), ("queues", QUEUES), ("contracts", [])):
            path = tmp / (name + ".json")
            path.write_text(json.dumps(payload), encoding="utf-8")
            paths[name] = str(path)
        command = [
            sys.executable,
            "-m",
            "ticket_router",
            "--tickets",
            paths["tickets"],
            "--customers",
            paths["customers"],
            "--queues",
            paths["queues"],
            "--contracts",
            paths["contracts"],
            "--output-dir",
            str(output_dir),
        ]
        if as_of is not None:
            command += ["--as-of", as_of]
        return subprocess.run(command, cwd=str(ROOT), capture_output=True, text=True)


def read_assignments(path):
    with Path(path).open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        return reader.fieldnames, list(reader)


def as_csv_rows(rows):
    return [
        {column: "" if row.get(column) is None else str(row.get(column)) for column in ASSIGNMENT_COLUMNS}
        for row in rows
    ]


class SlaBreachTests(unittest.TestCase):
    def setUp(self):
        self.rows = route_tickets(TICKETS, CUSTOMERS, QUEUES)

    def test_groups_overdue_assignments_by_queue_in_assignment_order(self):
        breaches = build_sla_breaches(self.rows, "2026-12-01T05:00:00Z")
        self.assertEqual(
            breaches,
            {
                "fast": {"overdue_count": 2, "ticket_ids": ["t3", "t1"]},
                "slow": {"overdue_count": 1, "ticket_ids": ["t2"]},
            },
        )

    def test_due_at_equal_to_as_of_is_not_overdue(self):
        breaches = build_sla_breaches(self.rows, "2026-12-01T04:00:00Z")
        self.assertEqual(breaches["fast"]["ticket_ids"], ["t3", "t1"])

        breaches = build_sla_breaches(self.rows, "2026-12-01T05:00:00Z")
        # t4 is due exactly at 05:00Z, so it must be excluded.
        self.assertNotIn("t4", breaches["fast"]["ticket_ids"])

    def test_as_of_offset_is_compared_in_utc(self):
        breaches = build_sla_breaches(self.rows, "2026-12-01T06:00:00+01:00")
        self.assertEqual(
            breaches,
            {
                "fast": {"overdue_count": 2, "ticket_ids": ["t3", "t1"]},
                "slow": {"overdue_count": 1, "ticket_ids": ["t2"]},
            },
        )

    def test_no_overdue_tickets_yields_empty_object(self):
        self.assertEqual(build_sla_breaches(self.rows, "2026-12-01T00:00:00Z"), {})

    def test_cli_writes_breaches_from_final_csv_assignments(self):
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp) / "reports"
            result = run_cli(output_dir, "2026-12-01T05:00:00Z")
            self.assertEqual(result.returncode, 0, result.stderr)
            fieldnames, assignments = read_assignments(output_dir / "assignments.csv")
            breaches = json.loads((output_dir / "sla_breaches.json").read_text(encoding="utf-8"))
        self.assertEqual(fieldnames, ASSIGNMENT_COLUMNS)
        self.assertEqual(assignments, as_csv_rows(self.rows))
        self.assertEqual([row["ticket_id"] for row in assignments], ["t3", "t1", "t2", "t4"])
        self.assertEqual(
            breaches,
            {
                "fast": {"overdue_count": 2, "ticket_ids": ["t3", "t1"]},
                "slow": {"overdue_count": 1, "ticket_ids": ["t2"]},
            },
        )

    def test_cli_writes_empty_object_when_nothing_is_overdue(self):
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp) / "reports"
            result = run_cli(output_dir, "2026-01-01T00:00:00Z")
            self.assertEqual(result.returncode, 0, result.stderr)
            breaches = json.loads((output_dir / "sla_breaches.json").read_text(encoding="utf-8"))
        self.assertEqual(breaches, {})

    def test_cli_requires_as_of(self):
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp) / "reports"
            result = run_cli(output_dir, None)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("--as-of", result.stderr)
            self.assertFalse((output_dir / "assignments.csv").exists())

    def test_cli_rejects_invalid_as_of(self):
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp) / "reports"
            result = run_cli(output_dir, "not-a-timestamp")
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse((output_dir / "assignments.csv").exists())


if __name__ == "__main__":
    unittest.main()
