import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from ticket_router.reports import summarize_sla_breaches
from ticket_router.routing import route_tickets

ROOT = Path(__file__).resolve().parent.parent


def ticket(ticket_id="t1", customer_id="c1", category="billing", severity="P1",
           opened_at="2026-12-01T08:00:00Z", contract=None):
    return {
        "ticket_id": ticket_id,
        "customer_id": customer_id,
        "service_contract_id": contract,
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


def contract(contract_id, routes):
    return {"contract_id": contract_id, "routes": routes}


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
        self.assertEqual(row["routed_by"], "queue")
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


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.customers = [{"customer_id": "c1", "region": "west"}]
        self.queues = [
            queue("generic", ["billing"], ["west"], rank=1, sla_hours=24),
        ]

    def test_contract_route_overrides_rank_region_and_sla(self):
        tickets = [ticket(contract="c-gold")]
        contracts = [contract("c-gold", {"billing": {"queue_id": "vip-east", "sla_hours": 2}})]
        row = route_tickets(tickets, self.customers, self.queues, contracts)[0]
        self.assertEqual(row["queue_id"], "vip-east")
        self.assertEqual(row["routed_by"], "contract")
        self.assertEqual(row["service_contract_id"], "c-gold")
        # 2h from the contract, not 24h from the generic queue.
        self.assertEqual(row["due_at"], "2026-12-01T10:00:00Z")

    def test_contract_bypasses_region_filter(self):
        # The contract queue is reachable even though no queue serves the region.
        tickets = [ticket(contract="c-gold")]
        customers = [{"customer_id": "c1", "region": "north"}]
        contracts = [contract("c-gold", {"billing": {"queue_id": "vip", "sla_hours": 5}})]
        row = route_tickets(tickets, customers, self.queues, contracts)[0]
        self.assertEqual((row["queue_id"], row["routed_by"]), ("vip", "contract"))

    def test_known_contract_without_category_route_falls_back_to_queue(self):
        tickets = [ticket(category="refunds", contract="c-plain")]
        queues = [queue("refunds-west", ["refunds"], ["west"], rank=4, sla_hours=8)]
        contracts = [contract("c-plain", {"billing": {"queue_id": "x", "sla_hours": 1}})]
        row = route_tickets(tickets, self.customers, queues, contracts)[0]
        self.assertEqual(row["queue_id"], "refunds-west")
        self.assertEqual(row["routed_by"], "queue")
        self.assertEqual(row["due_at"], "2026-12-01T16:00:00Z")

    def test_contract_without_routes_falls_back_to_queue(self):
        tickets = [ticket(contract="c-empty")]
        contracts = [contract("c-empty", {})]
        row = route_tickets(tickets, self.customers, self.queues, contracts)[0]
        self.assertEqual((row["queue_id"], row["routed_by"]), ("generic", "queue"))

    def test_unknown_contract_id_fails(self):
        tickets = [ticket(contract="c-missing")]
        with self.assertRaises(ValueError) as caught:
            route_tickets(tickets, self.customers, self.queues, [])
        self.assertIn("c-missing", str(caught.exception))

    def test_ticket_without_contract_uses_queue(self):
        tickets = [ticket(contract=None)]
        row = route_tickets(tickets, self.customers, self.queues, [])[0]
        self.assertEqual((row["routed_by"], row["service_contract_id"]), ("queue", None))

    def test_contract_routes_as_list_form(self):
        tickets = [ticket(contract="c-list")]
        contracts = [contract("c-list", [{"category": "billing", "queue_id": "vip", "sla_hours": 3}])]
        row = route_tickets(tickets, self.customers, self.queues, contracts)[0]
        self.assertEqual((row["queue_id"], row["routed_by"]), ("vip", "contract"))


class SlaBreachTests(unittest.TestCase):
    def test_groups_only_overdue_rows_and_keeps_assignment_order(self):
        assignments = [
            {"ticket_id": "t7", "queue_id": "b", "due_at": "2026-12-01T01:00:00Z"},
            {"ticket_id": "t8", "queue_id": "a", "due_at": "2026-12-01T02:00:00Z"},
            {"ticket_id": "t9", "queue_id": "b", "due_at": "2026-12-01T09:00:00Z"},
        ]
        self.assertEqual(
            summarize_sla_breaches(assignments, "2026-12-01T05:00:00Z"),
            {
                "b": {"overdue_count": 1, "ticket_ids": ["t7"]},
                "a": {"overdue_count": 1, "ticket_ids": ["t8"]},
            },
        )

    def test_no_overdue_rows_yields_empty_object(self):
        assignments = [{"ticket_id": "t1", "queue_id": "q", "due_at": "2026-12-01T05:00:00Z"}]
        self.assertEqual(summarize_sla_breaches(assignments, "2026-12-01T00:00:00Z"), {})

    def test_breaches_use_contract_queue_and_contract_sla(self):
        assignments = [
            {"ticket_id": "t1", "queue_id": "vip-east", "due_at": "2026-12-01T10:00:00Z"},
        ]
        self.assertEqual(
            summarize_sla_breaches(assignments, "2026-12-01T11:00:00Z"),
            {"vip-east": {"overdue_count": 1, "ticket_ids": ["t1"]}},
        )


class CommandLineTests(unittest.TestCase):
    COLUMNS = [
        "ticket_id", "customer_id", "service_contract_id", "category",
        "queue_id", "priority", "routed_by", "opened_at", "due_at",
    ]

    def run_cli(self, tickets, customers, queues, contracts, output_dir,
                as_of="2026-12-01T00:00:00Z", omit=None):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            paths = {}
            for name, payload in (
                ("tickets", {"tickets": tickets}),
                ("customers", {"customers": customers}),
                ("queues", {"queues": queues}),
                ("contracts", {"contracts": contracts}),
            ):
                path = tmp_path / "{}.json".format(name)
                path.write_text(json.dumps(payload), encoding="utf-8")
                paths[name] = str(path)
            command = [
                sys.executable, "-m", "ticket_router",
                "--tickets", paths["tickets"],
                "--customers", paths["customers"],
                "--queues", paths["queues"],
                "--contracts", paths["contracts"],
                "--output-dir", str(output_dir),
                "--as-of", as_of,
            ]
            if omit:
                index = command.index(omit)
                del command[index:index + 2]
            return subprocess.run(command, cwd=str(ROOT), capture_output=True, text=True)

    def test_writes_csv_with_expected_columns_and_creates_output_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp) / "nested" / "build"
            result = self.run_cli(
                [ticket()],
                [{"customer_id": "c1", "region": "west"}],
                [queue("q", ["billing"], ["west"], sla_hours=24)],
                [],
                output_dir,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            text = (output_dir / "assignments.csv").read_text(encoding="utf-8")
            reader = csv.DictReader(text.splitlines())
            self.assertEqual(reader.fieldnames, self.COLUMNS)
            self.assertEqual(
                list(reader),
                [{
                    "ticket_id": "t1",
                    "customer_id": "c1",
                    "service_contract_id": "",
                    "category": "billing",
                    "queue_id": "q",
                    "priority": "1",
                    "routed_by": "queue",
                    "opened_at": "2026-12-01T08:00:00Z",
                    "due_at": "2026-12-02T08:00:00Z",
                }],
            )
            self.assertEqual(
                json.loads((output_dir / "sla_breaches.json").read_text(encoding="utf-8")),
                {},
            )

    def test_removes_stale_assignments_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp) / "out"
            output_dir.mkdir()
            (output_dir / "assignments.json").write_text("[]\n", encoding="utf-8")
            result = self.run_cli(
                [ticket()],
                [{"customer_id": "c1", "region": "west"}],
                [queue("q", ["billing"], ["west"])],
                [],
                output_dir,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse((output_dir / "assignments.json").exists())
            self.assertTrue((output_dir / "assignments.csv").exists())

    def test_as_of_is_required(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_cli([], [], [], [], Path(tmp) / "out", omit="--as-of")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("--as-of", result.stderr)

    def test_contracts_is_required(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_cli([], [], [], [], Path(tmp) / "out", omit="--contracts")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("--contracts", result.stderr)

    def test_sla_breaches_grouped_by_queue_in_assignment_order(self):
        tickets = [
            ticket("t1", opened_at="2026-12-01T00:00:00Z"),
            ticket("t2", customer_id="c2", opened_at="2026-12-01T00:00:00Z"),
            ticket("t3", category="refunds", opened_at="2026-12-01T00:00:00Z"),
            ticket("t4", customer_id="c2", opened_at="2026-12-01T00:00:00Z"),
        ]
        customers = [
            {"customer_id": "c1", "region": "west"},
            {"customer_id": "c2", "region": "west"},
        ]
        queues = [
            queue("billing", ["billing"], ["west"], rank=1, sla_hours=5),
            queue("refunds", ["refunds"], ["west"], rank=2, sla_hours=24),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp) / "out"
            result = self.run_cli(tickets, customers, queues, [], output_dir,
                                  as_of="2026-12-01T08:00:00Z")
            self.assertEqual(result.returncode, 0, result.stderr)
            with (output_dir / "assignments.csv").open(encoding="utf-8", newline="") as stream:
                order = [row["ticket_id"] for row in csv.DictReader(stream)]
            self.assertEqual(order, ["t1", "t2", "t3", "t4"])
            self.assertEqual(
                json.loads((output_dir / "sla_breaches.json").read_text(encoding="utf-8")),
                {"billing": {"overdue_count": 3, "ticket_ids": ["t1", "t2", "t4"]}},
            )

    def test_due_at_equal_to_as_of_is_not_a_breach(self):
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp) / "out"
            result = self.run_cli(
                [ticket(opened_at="2026-12-01T00:00:00Z")],
                [{"customer_id": "c1", "region": "west"}],
                [queue("q", ["billing"], ["west"], sla_hours=24)],
                [],
                output_dir,
                as_of="2026-12-02T00:00:00Z",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                json.loads((output_dir / "sla_breaches.json").read_text(encoding="utf-8")),
                {},
            )

    def test_exits_nonzero_when_no_queue_matches(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_cli(
                [ticket(category="refunds")],
                [{"customer_id": "c1", "region": "west"}],
                [queue("q", ["billing"], ["west"])],
                [],
                Path(tmp) / "out",
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("no eligible queue", result.stderr)

    def test_exits_nonzero_on_unknown_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_cli(
                [ticket(contract="c-nope")],
                [{"customer_id": "c1", "region": "west"}],
                [queue("q", ["billing"], ["west"])],
                [],
                Path(tmp) / "out",
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("unknown contract", result.stderr)

    def test_exits_nonzero_on_bad_as_of(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_cli(
                [ticket()],
                [{"customer_id": "c1", "region": "west"}],
                [queue("q", ["billing"], ["west"])],
                [],
                Path(tmp) / "out",
                as_of="not-a-date",
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("ticket_router:", result.stderr)


if __name__ == "__main__":
    unittest.main()
