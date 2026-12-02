import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from ticket_router.reports import group_sla_breaches
from ticket_router.routing import route_tickets
from ticket_router.writer import write_assignments

ROOT = Path(__file__).resolve().parents[1]


def ticket(ticket_id, customer_id, category="billing", severity="P1", opened_at="2026-12-01T08:00:00Z"):
    return {
        "ticket_id": ticket_id,
        "customer_id": customer_id,
        "category": category,
        "severity": severity,
        "opened_at": opened_at,
    }


class TicketRouterRequirementTests(unittest.TestCase):
    def test_lowest_rank_among_all_eligible_queues(self):
        rows = route_tickets(
            [ticket("t1", "c1")],
            [{"customer_id": "c1", "region": "east"}],
            [
                {"queue_id": "q-high", "categories": ["billing"], "regions": ["east"], "rank": 9, "sla_hours": 4},
                {"queue_id": "q-low", "categories": ["billing"], "regions": ["east"], "rank": 2, "sla_hours": 8},
                {"queue_id": "q-mid", "categories": ["billing"], "regions": ["east"], "rank": 5, "sla_hours": 12},
            ],
        )
        self.assertEqual([row["queue_id"] for row in rows], ["q-low"])

    def test_ineligible_category_and_region_are_skipped(self):
        rows = route_tickets(
            [ticket("t1", "c1")],
            [{"customer_id": "c1", "region": "east"}],
            [
                {"queue_id": "wrong-region", "categories": ["billing"], "regions": ["west"], "rank": 1, "sla_hours": 4},
                {"queue_id": "wrong-category", "categories": ["refunds"], "regions": ["east"], "rank": 2, "sla_hours": 4},
                {"queue_id": "match", "categories": ["billing"], "regions": ["east"], "rank": 3, "sla_hours": 4},
            ],
        )
        self.assertEqual([row["queue_id"] for row in rows], ["match"])

    def test_severity_priority_mapping_and_input_order(self):
        tickets = [
            ticket("t1", "c1", severity="P3", opened_at="2026-12-01T01:00:00Z"),
            ticket("t2", "c1", severity="P1", opened_at="2026-12-01T02:00:00Z"),
            ticket("t3", "c1", severity="P4", opened_at="2026-12-01T03:00:00Z"),
            ticket("t4", "c1", severity="P2", opened_at="2026-12-01T04:00:00Z"),
        ]
        rows = route_tickets(
            tickets,
            [{"customer_id": "c1", "region": "east"}],
            [{"queue_id": "q1", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 2}],
        )
        self.assertEqual([row["ticket_id"] for row in rows], ["t1", "t2", "t3", "t4"])
        self.assertEqual([row["priority"] for row in rows], [3, 1, 4, 2])

    def test_no_eligible_queue_fails(self):
        with self.assertRaises(ValueError):
            route_tickets(
                [ticket("t1", "c1", category="returns")],
                [{"customer_id": "c1", "region": "east"}],
                [{"queue_id": "q1", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 2}],
            )

    def test_sla_breaches_group_by_queue_strictly_before_as_of(self):
        assignments = [
            {"ticket_id": "t1", "queue_id": "q1", "due_at": "2026-12-01T10:00:00Z"},
            {"ticket_id": "t2", "queue_id": "q2", "due_at": "2026-12-01T11:00:00Z"},
            {"ticket_id": "t3", "queue_id": "q1", "due_at": "2026-12-01T09:00:00Z"},
            {"ticket_id": "t4", "queue_id": "q2", "due_at": "2026-12-01T12:00:00Z"},
        ]
        self.assertEqual(
            group_sla_breaches(assignments, "2026-12-01T12:00:00Z"),
            {
                "q1": {"overdue_count": 2, "ticket_ids": ["t1", "t3"]},
                "q2": {"overdue_count": 1, "ticket_ids": ["t2"]},
            },
        )
        # A due_at exactly equal to --as-of is not overdue.
        self.assertEqual(group_sla_breaches(assignments, "2026-12-01T09:00:00Z"), {})

    def test_writer_creates_missing_directory_and_exact_fields(self):
        rows = route_tickets(
            [ticket("t1", "c1")],
            [{"customer_id": "c1", "region": "east"}],
            [{"queue_id": "q1", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 2}],
        )
        with tempfile.TemporaryDirectory() as temporary:
            output_dir = Path(temporary) / "nested" / "build"
            write_assignments(output_dir, rows)
            written = json.loads((output_dir / "assignments.json").read_text(encoding="utf-8"))

        self.assertEqual(
            sorted(written[0]),
            sorted(["ticket_id", "customer_id", "category", "queue_id", "priority", "opened_at", "due_at"]),
        )
        self.assertEqual(written[0]["due_at"], "2026-12-01T10:00:00Z")

    def _run_cli(self, tickets, customers, queues, output_dir, as_of="2026-12-01T00:00:00Z", omit_as_of=False):
        command = [
            sys.executable,
            "-m",
            "ticket_router",
            "--tickets",
            str(tickets),
            "--customers",
            str(customers),
            "--queues",
            str(queues),
            "--output-dir",
            str(output_dir),
        ]
        if not omit_as_of:
            command.extend(["--as-of", as_of])
        return subprocess.run(
            command,
            cwd=ROOT,
            capture_output=True,
            text=True,
        )

    def _write_inputs(self, directory, tickets, customers, queues, bare=False):
        paths = []
        for name, values in (("tickets", tickets), ("customers", customers), ("queues", queues)):
            path = Path(directory) / (name + ".json")
            payload = values if bare else {name: values}
            path.write_text(json.dumps(payload), encoding="utf-8")
            paths.append(path)
        return paths

    def test_cli_writes_assignments_and_creates_output_dir(self):
        with tempfile.TemporaryDirectory() as temporary:
            tickets, customers, queues = self._write_inputs(
                temporary,
                [ticket("t1", "c1", severity="P2")],
                [{"customer_id": "c1", "region": "east"}],
                [{"queue_id": "q1", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 36}],
            )
            output_dir = Path(temporary) / "missing" / "build"
            result = self._run_cli(tickets, customers, queues, output_dir)
            self.assertEqual(result.returncode, 0, result.stderr)
            rows = json.loads((output_dir / "assignments.json").read_text(encoding="utf-8"))
            breaches = json.loads((output_dir / "sla_breaches.json").read_text(encoding="utf-8"))

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["queue_id"], "q1")
        self.assertEqual(rows[0]["priority"], 2)
        self.assertEqual(rows[0]["due_at"], "2026-12-02T20:00:00Z")
        self.assertEqual(breaches, {})

    def test_cli_writes_grouped_sla_breaches_and_preserves_assignments(self):
        ticket_rows = [
            ticket("t1", "c1", opened_at="2026-12-01T00:00:00Z"),
            ticket("t2", "c2", opened_at="2026-12-01T00:00:00Z"),
            ticket("t3", "c1", opened_at="2026-12-01T01:00:00Z"),
            ticket("t4", "c2", opened_at="2026-12-01T03:00:00Z"),
        ]
        customer_rows = [
            {"customer_id": "c1", "region": "east"},
            {"customer_id": "c2", "region": "west"},
        ]
        queue_rows = [
            {"queue_id": "q-east", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 2},
            {"queue_id": "q-west", "categories": ["billing"], "regions": ["west"], "rank": 1, "sla_hours": 1},
        ]
        with tempfile.TemporaryDirectory() as temporary:
            tickets, customers, queues = self._write_inputs(
                temporary, ticket_rows, customer_rows, queue_rows
            )
            output_dir = Path(temporary) / "build"
            result = self._run_cli(
                tickets, customers, queues, output_dir, as_of="2026-12-01T04:00:00Z"
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            assignments = json.loads((output_dir / "assignments.json").read_text(encoding="utf-8"))
            breaches = json.loads((output_dir / "sla_breaches.json").read_text(encoding="utf-8"))

        self.assertEqual(assignments, route_tickets(ticket_rows, customer_rows, queue_rows))
        self.assertEqual(
            breaches,
            {
                "q-east": {"overdue_count": 2, "ticket_ids": ["t1", "t3"]},
                "q-west": {"overdue_count": 1, "ticket_ids": ["t2"]},
            },
        )

    def test_cli_requires_as_of(self):
        with tempfile.TemporaryDirectory() as temporary:
            tickets, customers, queues = self._write_inputs(
                temporary,
                [ticket("t1", "c1")],
                [{"customer_id": "c1", "region": "east"}],
                [{"queue_id": "q1", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 2}],
            )
            output_dir = Path(temporary) / "build"
            result = self._run_cli(tickets, customers, queues, output_dir, omit_as_of=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn("--as-of", result.stderr)
            self.assertFalse((output_dir / "assignments.json").exists())
            self.assertFalse((output_dir / "sla_breaches.json").exists())

    def test_cli_accepts_bare_list_input_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            tickets, customers, queues = self._write_inputs(
                temporary,
                [ticket("t1", "c1")],
                [{"customer_id": "c1", "region": "east"}],
                [{"queue_id": "q1", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 2}],
                bare=True,
            )
            output_dir = Path(temporary) / "build"
            result = self._run_cli(tickets, customers, queues, output_dir)
            self.assertEqual(result.returncode, 0, result.stderr)
            rows = json.loads((output_dir / "assignments.json").read_text(encoding="utf-8"))

        self.assertEqual([row["ticket_id"] for row in rows], ["t1"])

    def test_cli_fails_when_no_queue_is_eligible(self):
        with tempfile.TemporaryDirectory() as temporary:
            tickets, customers, queues = self._write_inputs(
                temporary,
                [ticket("t1", "c1", category="returns")],
                [{"customer_id": "c1", "region": "east"}],
                [{"queue_id": "q1", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 2}],
            )
            output_dir = Path(temporary) / "build"
            result = self._run_cli(tickets, customers, queues, output_dir)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("no eligible queue", result.stderr)
            self.assertFalse((output_dir / "assignments.json").exists())


if __name__ == "__main__":
    unittest.main()
