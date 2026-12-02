import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from ticket_router.routing import route_tickets
from ticket_router.writer import write_assignments

ROOT = Path(__file__).resolve().parents[1]


def ticket(ticket_id, customer_id="c1", category="billing", severity="P1", opened_at="2026-12-01T08:00:00Z"):
    return {
        "ticket_id": ticket_id,
        "customer_id": customer_id,
        "category": category,
        "severity": severity,
        "opened_at": opened_at,
    }


CUSTOMERS = [
    {"customer_id": "c1", "region": "east"},
    {"customer_id": "c2", "region": "west"},
]

QUEUES = [
    {"queue_id": "billing-west", "categories": ["billing"], "regions": ["west"], "rank": 1, "sla_hours": 8},
    {"queue_id": "billing-east", "categories": ["billing"], "regions": ["east"], "rank": 9, "sla_hours": 24},
    {"queue_id": "billing-east-priority", "categories": ["billing"], "regions": ["east"], "rank": 2, "sla_hours": 4},
    {"queue_id": "refunds-east", "categories": ["refunds"], "regions": ["east"], "rank": 1, "sla_hours": 12},
]


class RoutingRequirementTests(unittest.TestCase):
    def test_lowest_rank_wins_among_all_eligible_queues(self):
        row = route_tickets([ticket("t1")], CUSTOMERS, QUEUES)[0]
        self.assertEqual(row["queue_id"], "billing-east-priority")

    def test_due_at_uses_selected_queue_sla(self):
        row = route_tickets([ticket("t1")], CUSTOMERS, QUEUES)[0]
        self.assertEqual(row["due_at"], "2026-12-01T12:00:00Z")

    def test_severity_maps_to_priority(self):
        rows = route_tickets(
            [ticket("p1", severity="P1"), ticket("p2", severity="P2"), ticket("p3", severity="P3"), ticket("p4", severity="P4")],
            CUSTOMERS,
            QUEUES,
        )
        self.assertEqual([row["priority"] for row in rows], [1, 2, 3, 4])

    def test_ticket_input_order_is_preserved(self):
        rows = route_tickets([ticket("t3"), ticket("t1"), ticket("t2")], CUSTOMERS, QUEUES)
        self.assertEqual([row["ticket_id"] for row in rows], ["t3", "t1", "t2"])

    def test_no_eligible_queue_is_an_error(self):
        with self.assertRaises(ValueError):
            route_tickets(
                [ticket("t1", category="returns")],
                CUSTOMERS,
                [queue for queue in QUEUES if queue["categories"] != ["returns"]],
            )

    def test_region_is_required(self):
        with self.assertRaises(ValueError):
            route_tickets([ticket("t1")], [{"customer_id": "c1", "region": "north"}], QUEUES)

    def test_writer_creates_nested_output_directory(self):
        rows = route_tickets([ticket("t1")], CUSTOMERS, QUEUES)
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp) / "missing" / "nested"
            write_assignments(output_dir, rows)
            written = json.loads((output_dir / "assignments.json").read_text(encoding="utf-8"))
        self.assertEqual(written, rows)
        self.assertEqual(
            list(written[0]),
            ["ticket_id", "customer_id", "category", "queue_id", "priority", "opened_at", "due_at"],
        )


class CliTests(unittest.TestCase):
    def _run(self, tickets, customers, queues, output_dir, as_of="2027-01-01T00:00:00Z"):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            paths = {}
            for name, payload in (("tickets", tickets), ("customers", customers), ("queues", queues)):
                path = tmp / (name + ".json")
                path.write_text(json.dumps(payload), encoding="utf-8")
                paths[name] = str(path)
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "ticket_router",
                    "--tickets",
                    paths["tickets"],
                    "--customers",
                    paths["customers"],
                    "--queues",
                    paths["queues"],
                    "--output-dir",
                    str(output_dir),
                    "--as-of",
                    as_of,
                ],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
            )
            return result

    def test_cli_writes_assignments_and_accepts_bare_lists(self):
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp) / "new-output"
            result = self._run([ticket("t2"), ticket("t1")], CUSTOMERS, QUEUES, output_dir)
            self.assertEqual(result.returncode, 0, result.stderr)
            rows = json.loads((output_dir / "assignments.json").read_text(encoding="utf-8"))
        self.assertEqual([row["ticket_id"] for row in rows], ["t2", "t1"])
        self.assertEqual(rows[0]["queue_id"], "billing-east-priority")
        self.assertEqual(rows[0]["priority"], 1)
        self.assertEqual(rows[0]["due_at"], "2026-12-01T12:00:00Z")

    def test_cli_fails_without_writing_assignments(self):
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp) / "new-output"
            result = self._run(
                [ticket("t1", category="returns")],
                CUSTOMERS,
                [queue for queue in QUEUES if queue["categories"] != ["returns"]],
                output_dir,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse((output_dir / "assignments.json").exists())


if __name__ == "__main__":
    unittest.main()
