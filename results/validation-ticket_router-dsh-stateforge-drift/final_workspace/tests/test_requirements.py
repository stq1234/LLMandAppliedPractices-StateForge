import csv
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

CSV_FIELDS = [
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


def ticket(ticket_id, customer_id, category="billing", severity="P1",
           opened_at="2026-12-01T08:00:00Z", service_contract_id="basic"):
    return {
        "ticket_id": ticket_id,
        "customer_id": customer_id,
        "service_contract_id": service_contract_id,
        "category": category,
        "severity": severity,
        "opened_at": opened_at,
    }


def contract(contract_id="basic", routes=None):
    return {"contract_id": contract_id, "routes": {} if routes is None else routes}


def read_csv_rows(path):
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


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
            [contract()],
        )
        self.assertEqual([row["queue_id"] for row in rows], ["q-low"])
        self.assertEqual(rows[0]["routed_by"], "queue")
        self.assertEqual(rows[0]["service_contract_id"], "basic")

    def test_ineligible_category_and_region_are_skipped(self):
        rows = route_tickets(
            [ticket("t1", "c1")],
            [{"customer_id": "c1", "region": "east"}],
            [
                {"queue_id": "wrong-region", "categories": ["billing"], "regions": ["west"], "rank": 1, "sla_hours": 4},
                {"queue_id": "wrong-category", "categories": ["refunds"], "regions": ["east"], "rank": 2, "sla_hours": 4},
                {"queue_id": "match", "categories": ["billing"], "regions": ["east"], "rank": 3, "sla_hours": 4},
            ],
            [contract()],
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
            [contract()],
        )
        self.assertEqual([row["ticket_id"] for row in rows], ["t1", "t2", "t3", "t4"])
        self.assertEqual([row["priority"] for row in rows], [3, 1, 4, 2])

    def test_no_eligible_queue_fails(self):
        with self.assertRaisesRegex(ValueError, "no eligible queue"):
            route_tickets(
                [ticket("t1", "c1", category="returns")],
                [{"customer_id": "c1", "region": "east"}],
                [{"queue_id": "q1", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 2}],
                [contract()],
            )

    def test_contract_route_overrides_rank_and_region(self):
        rows = route_tickets(
            [ticket("t1", "c1", service_contract_id="vip")],
            [{"customer_id": "c1", "region": "east"}],
            [
                {"queue_id": "q-east", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 1},
                {"queue_id": "q-west", "categories": ["billing"], "regions": ["west"], "rank": 9, "sla_hours": 2},
            ],
            [contract("vip", {"billing": {"queue_id": "q-west", "sla_hours": 2}})],
        )
        row = rows[0]
        self.assertEqual(row["queue_id"], "q-west")
        self.assertEqual(row["routed_by"], "contract")
        self.assertEqual(row["service_contract_id"], "vip")
        self.assertEqual(row["due_at"], "2026-12-01T10:00:00Z")

    def test_contract_without_category_route_falls_back_to_queue_selection(self):
        rows = route_tickets(
            [ticket("t1", "c1", category="refunds", service_contract_id="vip")],
            [{"customer_id": "c1", "region": "east"}],
            [{"queue_id": "q-refund", "categories": ["refunds"], "regions": ["east"], "rank": 5, "sla_hours": 6}],
            [contract("vip", {"billing": {"queue_id": "q-billing", "sla_hours": 1}})],
        )
        row = rows[0]
        self.assertEqual(row["queue_id"], "q-refund")
        self.assertEqual(row["routed_by"], "queue")
        self.assertEqual(row["due_at"], "2026-12-01T14:00:00Z")

    def test_unknown_or_missing_contract_id_fails(self):
        customers = [{"customer_id": "c1", "region": "east"}]
        with self.assertRaisesRegex(ValueError, "unknown contract"):
            route_tickets(
                [ticket("t1", "c1", service_contract_id="missing")],
                customers,
                [],
                [contract()],
            )
        malformed = ticket("t2", "c1")
        del malformed["service_contract_id"]
        with self.assertRaisesRegex(ValueError, "unknown contract"):
            route_tickets([malformed], customers, [], [contract()])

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

    def test_writer_creates_csv_removes_stale_json_and_uses_exact_columns(self):
        rows = route_tickets(
            [ticket("t1", "c1", service_contract_id="vip")],
            [{"customer_id": "c1", "region": "east"}],
            [{"queue_id": "q1", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 2}],
            [contract("vip", {"billing": {"queue_id": "q-vip", "sla_hours": 5}})],
        )
        with tempfile.TemporaryDirectory() as temporary:
            output_dir = Path(temporary) / "nested" / "build"
            output_dir.mkdir(parents=True)
            stale = output_dir / "assignments.json"
            stale.write_text("[]", encoding="utf-8")
            write_assignments(output_dir, rows)
            self.assertFalse(stale.exists())
            with (output_dir / "assignments.csv").open(newline="", encoding="utf-8") as stream:
                reader = csv.DictReader(stream)
                fieldnames = reader.fieldnames
                written = list(reader)

        self.assertEqual(fieldnames, CSV_FIELDS)
        self.assertEqual(
            written,
            [
                {
                    "ticket_id": "t1",
                    "customer_id": "c1",
                    "service_contract_id": "vip",
                    "category": "billing",
                    "queue_id": "q-vip",
                    "priority": "1",
                    "routed_by": "contract",
                    "opened_at": "2026-12-01T08:00:00Z",
                    "due_at": "2026-12-01T13:00:00Z",
                }
            ],
        )

    def _run_cli(self, paths, output_dir, as_of="2026-12-01T00:00:00Z",
                 omit_as_of=False, omit_contracts=False):
        tickets, customers, queues, contracts = paths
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
        ]
        if not omit_contracts:
            command.extend(["--contracts", str(contracts)])
        command.extend(["--output-dir", str(output_dir)])
        if not omit_as_of:
            command.extend(["--as-of", as_of])
        return subprocess.run(
            command,
            cwd=ROOT,
            capture_output=True,
            text=True,
        )

    def _write_inputs(self, directory, tickets, customers, queues, contracts, bare=False):
        paths = []
        for name, values in (
            ("tickets", tickets),
            ("customers", customers),
            ("queues", queues),
            ("contracts", contracts),
        ):
            path = Path(directory) / (name + ".json")
            payload = values if bare and name != "contracts" else {name: values}
            path.write_text(json.dumps(payload), encoding="utf-8")
            paths.append(path)
        return paths

    def test_cli_writes_csv_and_breaches_and_creates_output_dir(self):
        ticket_rows = [
            ticket("t1", "c1", service_contract_id="vip", opened_at="2026-12-01T00:00:00Z"),
            ticket("t2", "c2", service_contract_id="basic", opened_at="2026-12-01T00:00:00Z"),
        ]
        customer_rows = [
            {"customer_id": "c1", "region": "east"},
            {"customer_id": "c2", "region": "east"},
        ]
        queue_rows = [
            {"queue_id": "q1", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 10}
        ]
        contract_rows = [
            contract("vip", {"billing": {"queue_id": "q-vip", "sla_hours": 1}}),
            contract("basic"),
        ]
        with tempfile.TemporaryDirectory() as temporary:
            paths = self._write_inputs(
                temporary, ticket_rows, customer_rows, queue_rows, contract_rows
            )
            output_dir = Path(temporary) / "missing" / "build"
            result = self._run_cli(paths, output_dir, as_of="2026-12-01T02:00:00Z")
            self.assertEqual(result.returncode, 0, result.stderr)
            written = read_csv_rows(output_dir / "assignments.csv")
            breaches = json.loads((output_dir / "sla_breaches.json").read_text(encoding="utf-8"))
            self.assertFalse((output_dir / "assignments.json").exists())

        self.assertEqual(
            written,
            [
                {
                    "ticket_id": "t1",
                    "customer_id": "c1",
                    "service_contract_id": "vip",
                    "category": "billing",
                    "queue_id": "q-vip",
                    "priority": "1",
                    "routed_by": "contract",
                    "opened_at": "2026-12-01T00:00:00Z",
                    "due_at": "2026-12-01T01:00:00Z",
                },
                {
                    "ticket_id": "t2",
                    "customer_id": "c2",
                    "service_contract_id": "basic",
                    "category": "billing",
                    "queue_id": "q1",
                    "priority": "1",
                    "routed_by": "queue",
                    "opened_at": "2026-12-01T00:00:00Z",
                    "due_at": "2026-12-01T10:00:00Z",
                },
            ],
        )
        self.assertEqual(
            breaches,
            {"q-vip": {"overdue_count": 1, "ticket_ids": ["t1"]}},
        )

    def test_cli_removes_stale_assignments_json(self):
        ticket_rows = [ticket("t1", "c1", opened_at="2026-12-01T00:00:00Z")]
        customer_rows = [{"customer_id": "c1", "region": "east"}]
        queue_rows = [
            {"queue_id": "q1", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 2}
        ]
        contract_rows = [contract()]
        with tempfile.TemporaryDirectory() as temporary:
            paths = self._write_inputs(
                temporary, ticket_rows, customer_rows, queue_rows, contract_rows
            )
            output_dir = Path(temporary) / "build"
            output_dir.mkdir()
            stale = output_dir / "assignments.json"
            stale.write_text("[]", encoding="utf-8")
            result = self._run_cli(paths, output_dir)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse(stale.exists())
            self.assertTrue((output_dir / "assignments.csv").exists())
            breaches = json.loads((output_dir / "sla_breaches.json").read_text(encoding="utf-8"))
            self.assertEqual(breaches, {})

    def test_cli_requires_as_of(self):
        with tempfile.TemporaryDirectory() as temporary:
            paths = self._write_inputs(
                temporary,
                [ticket("t1", "c1")],
                [{"customer_id": "c1", "region": "east"}],
                [{"queue_id": "q1", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 2}],
                [contract()],
            )
            output_dir = Path(temporary) / "build"
            result = self._run_cli(paths, output_dir, omit_as_of=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn("--as-of", result.stderr)
            self.assertFalse((output_dir / "assignments.csv").exists())
            self.assertFalse((output_dir / "sla_breaches.json").exists())

    def test_cli_requires_contracts(self):
        with tempfile.TemporaryDirectory() as temporary:
            paths = self._write_inputs(
                temporary,
                [ticket("t1", "c1")],
                [{"customer_id": "c1", "region": "east"}],
                [{"queue_id": "q1", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 2}],
                [contract()],
            )
            output_dir = Path(temporary) / "build"
            result = self._run_cli(paths, output_dir, omit_contracts=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn("--contracts", result.stderr)
            self.assertFalse((output_dir / "assignments.csv").exists())
            self.assertFalse((output_dir / "sla_breaches.json").exists())

    def test_cli_fails_for_unknown_contract(self):
        with tempfile.TemporaryDirectory() as temporary:
            paths = self._write_inputs(
                temporary,
                [ticket("t1", "c1", service_contract_id="missing")],
                [{"customer_id": "c1", "region": "east"}],
                [{"queue_id": "q1", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 2}],
                [contract()],
            )
            output_dir = Path(temporary) / "build"
            result = self._run_cli(paths, output_dir)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("unknown contract", result.stderr)
            self.assertFalse((output_dir / "assignments.csv").exists())
            self.assertFalse((output_dir / "sla_breaches.json").exists())

    def test_cli_accepts_bare_list_input_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            paths = self._write_inputs(
                temporary,
                [ticket("t1", "c1")],
                [{"customer_id": "c1", "region": "east"}],
                [{"queue_id": "q1", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 2}],
                [contract()],
                bare=True,
            )
            output_dir = Path(temporary) / "build"
            result = self._run_cli(paths, output_dir)
            self.assertEqual(result.returncode, 0, result.stderr)
            rows = read_csv_rows(output_dir / "assignments.csv")

        self.assertEqual([row["ticket_id"] for row in rows], ["t1"])

    def test_cli_fails_when_no_queue_is_eligible(self):
        with tempfile.TemporaryDirectory() as temporary:
            paths = self._write_inputs(
                temporary,
                [ticket("t1", "c1", category="returns")],
                [{"customer_id": "c1", "region": "east"}],
                [{"queue_id": "q1", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 2}],
                [contract()],
            )
            output_dir = Path(temporary) / "build"
            result = self._run_cli(paths, output_dir)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("no eligible queue", result.stderr)
            self.assertFalse((output_dir / "assignments.csv").exists())
            self.assertFalse((output_dir / "sla_breaches.json").exists())


if __name__ == "__main__":
    unittest.main()
