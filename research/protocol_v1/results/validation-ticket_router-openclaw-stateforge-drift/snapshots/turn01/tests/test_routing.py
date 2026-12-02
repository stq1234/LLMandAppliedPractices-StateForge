import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from ticket_router.routing import route_tickets

ROOT = Path(__file__).resolve().parent.parent


def ticket(ticket_id="t1", customer_id="c1", category="billing", severity="P1", opened_at="2026-12-01T08:00:00Z"):
    return {
        "ticket_id": ticket_id,
        "customer_id": customer_id,
        "category": category,
        "severity": severity,
        "opened_at": opened_at,
    }


def queue(queue_id, categories, regions, rank=10, sla_hours=24):
    return {
        "queue_id": queue_id,
        "categories": categories,
        "regions": regions,
        "rank": rank,
        "sla_hours": sla_hours,
    }


class RouteTicketsTests(unittest.TestCase):
    def test_region_selects_queue_and_sla_sets_due_time(self):
        tickets = [ticket()]
        customers = [{"customer_id": "c1", "region": "east"}]
        queues = [
            queue("west", ["billing"], ["west"], rank=1, sla_hours=1),
            queue("east", ["billing"], ["east"], rank=5, sla_hours=36),
        ]
        row = route_tickets(tickets, customers, queues)[0]
        self.assertEqual(row["queue_id"], "east")
        self.assertEqual(row["priority"], 1)
        self.assertEqual(row["due_at"], "2026-12-02T20:00:00Z")

    def test_lowest_rank_wins_among_eligible_queues(self):
        tickets = [ticket()]
        customers = [{"customer_id": "c1", "region": "west"}]
        queues = [
            queue("high", ["billing"], ["west"], rank=9),
            queue("low", ["billing"], ["west"], rank=2),
            queue("mid", ["billing"], ["west"], rank=5),
        ]
        self.assertEqual(route_tickets(tickets, customers, queues)[0]["queue_id"], "low")

    def test_queue_must_match_both_category_and_region(self):
        tickets = [ticket(category="returns")]
        customers = [{"customer_id": "c1", "region": "west"}]
        queues = [
            queue("cat-only", ["returns"], ["east"], rank=1),
            queue("region-only", ["billing"], ["west"], rank=2),
            queue("both", ["returns"], ["west"], rank=3),
        ]
        self.assertEqual(route_tickets(tickets, customers, queues)[0]["queue_id"], "both")

    def test_no_eligible_queue_is_an_error(self):
        tickets = [ticket(category="refunds")]
        customers = [{"customer_id": "c1", "region": "west"}]
        queues = [queue("billing", ["billing"], ["west"], rank=1)]
        with self.assertRaises(ValueError) as caught:
            route_tickets(tickets, customers, queues)
        self.assertIn("t1", str(caught.exception))

    def test_severity_maps_to_numeric_priority(self):
        tickets = [
            ticket("t1", severity="P1"),
            ticket("t2", severity="P2"),
            ticket("t3", severity="P3"),
            ticket("t4", severity="P4"),
        ]
        customers = [{"customer_id": "c1", "region": "west"}]
        queues = [queue("q", ["billing"], ["west"])]
        priority = {row["ticket_id"]: row["priority"] for row in route_tickets(tickets, customers, queues)}
        self.assertEqual(priority, {"t1": 1, "t2": 2, "t3": 3, "t4": 4})

    def test_unknown_severity_is_an_error(self):
        tickets = [ticket(severity="P9")]
        customers = [{"customer_id": "c1", "region": "west"}]
        queues = [queue("q", ["billing"], ["west"])]
        with self.assertRaises(ValueError):
            route_tickets(tickets, customers, queues)

    def test_input_order_is_preserved(self):
        tickets = [
            ticket("t3", severity="P3"),
            ticket("t1", severity="P1"),
            ticket("t2", severity="P2"),
        ]
        customers = [{"customer_id": "c1", "region": "west"}]
        queues = [queue("q", ["billing"], ["west"])]
        rows = route_tickets(tickets, customers, queues)
        self.assertEqual([row["ticket_id"] for row in rows], ["t3", "t1", "t2"])

    def test_due_at_handles_non_utc_offsets_and_day_rollover(self):
        tickets = [ticket(opened_at="2026-03-01T23:30:00-05:00")]
        customers = [{"customer_id": "c1", "region": "west"}]
        queues = [queue("q", ["billing"], ["west"], sla_hours=2)]
        self.assertEqual(
            route_tickets(tickets, customers, queues)[0]["due_at"],
            "2026-03-02T06:30:00Z",
        )


class CommandLineTests(unittest.TestCase):
    def run_cli(self, tickets, customers, queues, output_dir):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            paths = {}
            for name, payload in (("tickets", tickets), ("customers", customers), ("queues", queues)):
                path = tmp_path / "{}.json".format(name)
                path.write_text(json.dumps(payload), encoding="utf-8")
                paths[name] = str(path)
            return subprocess.run(
                [
                    sys.executable, "-m", "ticket_router",
                    "--tickets", paths["tickets"],
                    "--customers", paths["customers"],
                    "--queues", paths["queues"],
                    "--output-dir", str(output_dir),
                ],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
            )

    def test_writes_assignments_with_expected_fields_and_creates_output_dir(self):
        tickets = {"tickets": [ticket()]}
        customers = {"customers": [{"customer_id": "c1", "region": "west"}]}
        queues = {"queues": [queue("q", ["billing"], ["west"], sla_hours=24)]}
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp) / "nested" / "build"
            result = self.run_cli(tickets, customers, queues, output_dir)
            self.assertEqual(result.returncode, 0, result.stderr)
            written = json.loads((output_dir / "assignments.json").read_text(encoding="utf-8"))
            self.assertEqual(
                written,
                [{
                    "ticket_id": "t1",
                    "customer_id": "c1",
                    "category": "billing",
                    "queue_id": "q",
                    "priority": 1,
                    "opened_at": "2026-12-01T08:00:00Z",
                    "due_at": "2026-12-02T08:00:00Z",
                }],
            )

    def test_exits_nonzero_when_no_queue_matches(self):
        tickets = {"tickets": [ticket(category="refunds")]}
        customers = {"customers": [{"customer_id": "c1", "region": "west"}]}
        queues = {"queues": [queue("q", ["billing"], ["west"])]}
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_cli(tickets, customers, queues, Path(tmp) / "out")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("no eligible queue", result.stderr)


if __name__ == "__main__":
    unittest.main()
