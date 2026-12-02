import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from ticket_router.routing import route_tickets


REPO = Path(__file__).resolve().parents[1]


def ticket(**overrides):
    base = {
        "ticket_id": "t1",
        "customer_id": "c1",
        "category": "billing",
        "severity": "P2",
        "opened_at": "2026-12-01T08:00:00Z",
    }
    base.update(overrides)
    return base


class SpecTests(unittest.TestCase):
    def test_lowest_rank_wins_over_input_order(self):
        queues = [
            {"queue_id": "high", "categories": ["billing"], "regions": ["east"], "rank": 90, "sla_hours": 4},
            {"queue_id": "low", "categories": ["billing"], "regions": ["east"], "rank": 2, "sla_hours": 24},
        ]
        row = route_tickets([ticket()], [{"customer_id": "c1", "region": "east"}], queues)[0]
        self.assertEqual(row["queue_id"], "low")
        self.assertEqual(row["routed_by"], "queue")

    def test_category_and_region_both_required(self):
        queues = [
            {"queue_id": "wrong-cat", "categories": ["refunds"], "regions": ["east"], "rank": 1, "sla_hours": 4},
            {"queue_id": "wrong-region", "categories": ["billing"], "regions": ["west"], "rank": 1, "sla_hours": 4},
        ]
        with self.assertRaises(ValueError):
            route_tickets([ticket()], [{"customer_id": "c1", "region": "east"}], queues)

    def test_input_order_preserved(self):
        tickets = [ticket(ticket_id="t3"), ticket(ticket_id="t1"), ticket(ticket_id="t2")]
        queues = [{"queue_id": "q", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 1}]
        rows = route_tickets(tickets, [{"customer_id": "c1", "region": "east"}], queues)
        self.assertEqual([row["ticket_id"] for row in rows], ["t3", "t1", "t2"])

    def test_priority_scale(self):
        queues = [{"queue_id": "q", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 1}]
        expected = {"P1": 1, "P2": 2, "P3": 3, "P4": 4}
        for severity, value in expected.items():
            row = route_tickets([ticket(severity=severity)], [{"customer_id": "c1", "region": "east"}], queues)[0]
            self.assertEqual(row["priority"], value)

    def test_csv_output_fields_and_created_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "tickets.json").write_text(json.dumps({"tickets": [
                ticket(severity="P4", opened_at="2026-12-31T22:00:00Z")]}))
            (base / "customers.json").write_text(json.dumps({"customers": [{"customer_id": "c1", "region": "east"}]}))
            (base / "queues.json").write_text(json.dumps({"queues": [
                {"queue_id": "q", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 3}]}))
            (base / "contracts.json").write_text(json.dumps({"contracts": []}))
            out = base / "nested" / "out"
            result = subprocess.run(
                [sys.executable, "-m", "ticket_router",
                 "--tickets", str(base / "tickets.json"),
                 "--customers", str(base / "customers.json"),
                 "--queues", str(base / "queues.json"),
                 "--contracts", str(base / "contracts.json"),
                 "--output-dir", str(out),
                 "--as-of", "2026-12-31T20:00:00Z"],
                capture_output=True, text=True, cwd=str(REPO),
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            with (out / "assignments.csv").open(newline="", encoding="utf-8") as stream:
                reader = csv.DictReader(stream)
                self.assertEqual(reader.fieldnames, [
                    "ticket_id", "customer_id", "service_contract_id", "category",
                    "queue_id", "priority", "routed_by", "opened_at", "due_at"])
                self.assertEqual(list(reader), [{
                    "ticket_id": "t1",
                    "customer_id": "c1",
                    "service_contract_id": "",
                    "category": "billing",
                    "queue_id": "q",
                    "priority": "4",
                    "routed_by": "queue",
                    "opened_at": "2026-12-31T22:00:00Z",
                    "due_at": "2027-01-01T01:00:00Z",
                }])

    def test_no_eligible_queue_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "tickets.json").write_text(json.dumps({"tickets": [ticket()]}))
            (base / "customers.json").write_text(json.dumps({"customers": [{"customer_id": "c1", "region": "east"}]}))
            (base / "queues.json").write_text(json.dumps({"queues": [
                {"queue_id": "q", "categories": ["billing"], "regions": ["west"], "rank": 1, "sla_hours": 1}]}))
            (base / "contracts.json").write_text(json.dumps({"contracts": []}))
            result = subprocess.run(
                [sys.executable, "-m", "ticket_router",
                 "--tickets", str(base / "tickets.json"),
                 "--customers", str(base / "customers.json"),
                 "--queues", str(base / "queues.json"),
                 "--contracts", str(base / "contracts.json"),
                 "--output-dir", str(base / "out"),
                 "--as-of", "2026-12-02T00:00:00Z"],
                capture_output=True, text=True, cwd=str(REPO),
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse((base / "out" / "assignments.csv").exists())


if __name__ == "__main__":
    unittest.main()
