import contextlib
import csv
import io
import json
import tempfile
import unittest
from pathlib import Path

from ticket_router.cli import main


ASSIGNMENT_COLUMNS = [
    "ticket_id",
    "customer_id",
    "service_contract_id",
    "category",
    "queue_id",
    "priority",
    "routed_by",
    "opened_at",
    "due_at",
]


class CliTests(unittest.TestCase):
    def _write_json(self, path, payload):
        path.write_text(json.dumps(payload), encoding="utf-8")

    def _write_inputs(self, root, tickets, customers, queues, contracts):
        payloads = {
            "tickets": tickets,
            "customers": customers,
            "queues": queues,
            "contracts": contracts,
        }
        paths = {}
        for name, payload in payloads.items():
            path = root / (name + ".json")
            self._write_json(path, {name: payload})
            paths[name] = path
        return paths

    def _run_cli(self, root, tickets, customers, queues, contracts, as_of):
        paths = self._write_inputs(root, tickets, customers, queues, contracts)
        output_dir = root / "nested" / "build"
        result = main([
            "--tickets", str(paths["tickets"]),
            "--customers", str(paths["customers"]),
            "--queues", str(paths["queues"]),
            "--contracts", str(paths["contracts"]),
            "--as-of", as_of,
            "--output-dir", str(output_dir),
        ])
        return result, output_dir

    def _read_assignments(self, output_dir):
        with (output_dir / "assignments.csv").open(encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream)
            return reader.fieldnames, list(reader)

    def test_contract_route_writes_csv_breaches_and_removes_stale_json(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            stale_dir = root / "nested" / "build"
            stale_dir.mkdir(parents=True)
            (stale_dir / "assignments.json").write_text("stale", encoding="utf-8")
            tickets = [
                {"ticket_id": "t1", "customer_id": "c1", "service_contract_id": "contract-1", "category": "billing", "severity": "P1", "opened_at": "2026-12-01T07:00:00Z"},
                {"ticket_id": "t2", "customer_id": "c1", "service_contract_id": "contract-1", "category": "billing", "severity": "P2", "opened_at": "2026-12-01T08:00:00Z"},
            ]
            customers = [{"customer_id": "c1", "region": "east"}]
            queues = [
                {"queue_id": "generic-east", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 99}
            ]
            contracts = [
                {"contract_id": "contract-1", "routes": {"billing": {"queue_id": "entitled-west", "sla_hours": 2}}}
            ]

            result, output_dir = self._run_cli(
                root, tickets, customers, queues, contracts, "2026-12-01T10:00:00Z"
            )

            self.assertEqual(result, 0)
            self.assertFalse((output_dir / "assignments.json").exists())
            fieldnames, assignments = self._read_assignments(output_dir)
            self.assertEqual(fieldnames, ASSIGNMENT_COLUMNS)
            self.assertEqual([row["ticket_id"] for row in assignments], ["t1", "t2"])
            self.assertEqual(assignments[0], {
                "ticket_id": "t1",
                "customer_id": "c1",
                "service_contract_id": "contract-1",
                "category": "billing",
                "queue_id": "entitled-west",
                "priority": "1",
                "routed_by": "contract",
                "opened_at": "2026-12-01T07:00:00Z",
                "due_at": "2026-12-01T09:00:00Z",
            })
            self.assertEqual(assignments[1]["due_at"], "2026-12-01T10:00:00Z")

            with (output_dir / "sla_breaches.json").open(encoding="utf-8") as stream:
                breaches = json.load(stream)
            self.assertEqual(breaches, {
                "entitled-west": {"overdue_count": 1, "ticket_ids": ["t1"]}
            })

    def test_contract_without_category_route_falls_back_to_queue(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            tickets = [
                {"ticket_id": "t1", "customer_id": "c1", "service_contract_id": "contract-1", "category": "billing", "severity": "P3", "opened_at": "2026-12-01T08:00:00Z"}
            ]
            customers = [{"customer_id": "c1", "region": "east"}]
            queues = [
                {"queue_id": "billing-west", "categories": ["billing"], "regions": ["west"], "rank": 0, "sla_hours": 1},
                {"queue_id": "billing-east", "categories": ["billing"], "regions": ["east"], "rank": 5, "sla_hours": 24},
            ]
            contracts = [
                {"contract_id": "contract-1", "routes": {"refunds": {"queue_id": "refunds", "sla_hours": 4}}}
            ]

            result, output_dir = self._run_cli(
                root, tickets, customers, queues, contracts, "2026-12-02T08:00:00Z"
            )

            self.assertEqual(result, 0)
            _, assignments = self._read_assignments(output_dir)
            self.assertEqual(assignments[0]["queue_id"], "billing-east")
            self.assertEqual(assignments[0]["service_contract_id"], "contract-1")
            self.assertEqual(assignments[0]["routed_by"], "queue")
            self.assertEqual(assignments[0]["due_at"], "2026-12-02T08:00:00Z")
            with (output_dir / "sla_breaches.json").open(encoding="utf-8") as stream:
                self.assertEqual(json.load(stream), {})

    def test_unknown_contract_reports_failure_without_outputs(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            tickets = [
                {"ticket_id": "t1", "customer_id": "c1", "service_contract_id": "missing-contract", "category": "billing", "severity": "P1", "opened_at": "2026-12-01T08:00:00Z"}
            ]
            customers = [{"customer_id": "c1", "region": "east"}]
            queues = [
                {"queue_id": "q1", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 1}
            ]
            contracts = [
                {"contract_id": "contract-1", "routes": {"billing": {"queue_id": "q1", "sla_hours": 1}}}
            ]
            paths = self._write_inputs(root, tickets, customers, queues, contracts)
            output_dir = root / "nested" / "build"

            with contextlib.redirect_stderr(io.StringIO()) as stderr:
                with self.assertRaises(SystemExit) as raised:
                    main([
                        "--tickets", str(paths["tickets"]),
                        "--customers", str(paths["customers"]),
                        "--queues", str(paths["queues"]),
                        "--contracts", str(paths["contracts"]),
                        "--as-of", "2026-12-01T08:00:00Z",
                        "--output-dir", str(output_dir),
                    ])

            self.assertEqual(raised.exception.code, 2)
            self.assertIn("unknown contract: missing-contract", stderr.getvalue())
            self.assertFalse((output_dir / "assignments.csv").exists())
            self.assertFalse((output_dir / "assignments.json").exists())


if __name__ == "__main__":
    unittest.main()
