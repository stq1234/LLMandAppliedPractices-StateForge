import csv
import json
import tempfile
import unittest
from pathlib import Path

from ticket_router.cli import main
from ticket_router.contracts import index_contracts
from ticket_router.reports import sla_breaches
from ticket_router.routing import route_tickets


TICKET = {"ticket_id": "t1", "customer_id": "c1", "category": "billing", "severity": "P1", "opened_at": "2026-12-01T08:00:00Z"}
CUSTOMER = {"customer_id": "c1", "region": "east"}
QUEUE_EAST = {"queue_id": "east", "categories": ["billing"], "regions": ["east"], "rank": 5, "sla_hours": 36}
QUEUE_WEST = {"queue_id": "west", "categories": ["billing"], "regions": ["west"], "rank": 1, "sla_hours": 1}


def route(ticket=None, contracts=None, queues=None):
    return route_tickets(
        [dict(TICKET, **(ticket or {}))],
        [CUSTOMER],
        queues if queues is not None else [QUEUE_EAST, QUEUE_WEST],
        index_contracts(contracts or []),
    )[0]


class TicketRoutingTests(unittest.TestCase):
    def test_region_selects_queue_and_sla_sets_due_time(self):
        row = route()
        self.assertEqual(row["queue_id"], "east")
        self.assertEqual(row["priority"], 1)
        self.assertEqual(row["routed_by"], "queue")
        self.assertIsNone(row["service_contract_id"])
        self.assertEqual(row["due_at"], "2026-12-02T20:00:00Z")

    def test_lowest_rank_wins_and_input_order_is_preserved(self):
        tickets = [
            {"ticket_id": "t2", "customer_id": "c1", "category": "billing", "severity": "P4", "opened_at": "2026-12-01T00:30:00Z"},
            {"ticket_id": "t1", "customer_id": "c1", "category": "billing", "severity": "P2", "opened_at": "2026-12-01T00:00:00Z"},
        ]
        customers = [{"customer_id": "c1", "region": "west"}]
        queues = [
            {"queue_id": "high", "categories": ["billing"], "regions": ["west"], "rank": 9, "sla_hours": 12},
            {"queue_id": "low", "categories": ["billing", "refunds"], "regions": ["west", "east"], "rank": 2, "sla_hours": 1},
        ]
        rows = route_tickets(tickets, customers, queues)
        self.assertEqual([row["ticket_id"] for row in rows], ["t2", "t1"])
        self.assertEqual([row["queue_id"] for row in rows], ["low", "low"])
        self.assertEqual([row["priority"] for row in rows], [4, 2])
        self.assertEqual(rows[0]["due_at"], "2026-12-01T01:30:00Z")

    def test_no_eligible_queue_raises(self):
        tickets = [dict(TICKET, category="legal")]
        with self.assertRaises(ValueError):
            route_tickets(tickets, [CUSTOMER], [QUEUE_EAST])

    def test_region_category_mismatch_raises(self):
        with self.assertRaises(ValueError):
            route_tickets([TICKET], [{"customer_id": "c1", "region": "north"}], [QUEUE_EAST])


class ValidationTests(unittest.TestCase):
    def test_malformed_collections_raise_value_error(self):
        with self.assertRaises(ValueError):
            route_tickets("nope", [CUSTOMER], [QUEUE_EAST])
        with self.assertRaises(ValueError):
            route_tickets(["nope"], [CUSTOMER], [QUEUE_EAST])
        with self.assertRaises(ValueError):
            route_tickets([TICKET], [CUSTOMER], "nope")

    def test_missing_ticket_field_names_the_ticket(self):
        ticket = {key: value for key, value in TICKET.items() if key != "opened_at"}
        with self.assertRaises(ValueError) as caught:
            route_tickets([ticket], [CUSTOMER], [QUEUE_EAST])
        self.assertIn("ticket[0] is missing opened_at", str(caught.exception))

    def test_bad_queue_rank_is_a_value_error(self):
        queues = [dict(QUEUE_EAST, rank="first")]
        with self.assertRaises(ValueError) as caught:
            route_tickets([TICKET], [CUSTOMER], queues)
        self.assertIn("rank", str(caught.exception))

    def test_category_list_must_be_a_list(self):
        queues = [dict(QUEUE_EAST, categories="billing")]
        with self.assertRaises(ValueError):
            route_tickets([TICKET], [CUSTOMER], queues)


class ContractRoutingTests(unittest.TestCase):
    CONTRACTS = [{
        "service_contract_id": "sc-1",
        "routes": {"billing": {"queue_id": "vip-desk", "sla_hours": 2}},
    }]

    def test_contract_route_overrides_queue_and_sla(self):
        row = route({"service_contract_id": "sc-1"}, self.CONTRACTS)
        self.assertEqual(row["service_contract_id"], "sc-1")
        self.assertEqual(row["queue_id"], "vip-desk")
        self.assertEqual(row["routed_by"], "contract")
        self.assertEqual(row["due_at"], "2026-12-01T10:00:00Z")

    def test_contract_route_bypasses_region_filter(self):
        # The contract queue belongs to another region and no generic queue matches.
        contracts = [{"service_contract_id": "sc-1", "routes": {"billing": {"queue_id": "apac-vip", "sla_hours": 4}}}]
        row = route({"service_contract_id": "sc-1"}, contracts, queues=[])
        self.assertEqual(row["queue_id"], "apac-vip")
        self.assertEqual(row["routed_by"], "contract")

    def test_valid_contract_without_route_falls_back_to_queue(self):
        contracts = [{"service_contract_id": "sc-1", "routes": {"refunds": {"queue_id": "vip", "sla_hours": 2}}}]
        row = route({"service_contract_id": "sc-1"}, contracts)
        self.assertEqual(row["routed_by"], "queue")
        self.assertEqual(row["queue_id"], "east")
        self.assertEqual(row["service_contract_id"], "sc-1")

    def test_unknown_contract_fails(self):
        with self.assertRaises(ValueError) as caught:
            route({"service_contract_id": "sc-nope"}, self.CONTRACTS)
        self.assertIn("unknown service contract", str(caught.exception))

    def test_unknown_contract_fails_even_without_matching_route(self):
        with self.assertRaises(ValueError):
            route({"service_contract_id": "sc-nope", "category": "legal"}, [])

    def test_route_list_form_is_accepted(self):
        contracts = [{"service_contract_id": "sc-1", "routes": [{"category": "billing", "queue_id": "vip", "sla_hours": 1}]}]
        row = route({"service_contract_id": "sc-1"}, contracts)
        self.assertEqual((row["queue_id"], row["routed_by"]), ("vip", "contract"))

    def test_contract_route_missing_sla_is_rejected(self):
        with self.assertRaises(ValueError):
            index_contracts([{"service_contract_id": "sc-1", "routes": {"billing": {"queue_id": "vip"}}}])

    def test_duplicate_contract_id_is_rejected(self):
        with self.assertRaises(ValueError):
            index_contracts([{"service_contract_id": "sc-1"}, {"service_contract_id": "sc-1"}])

    def test_malformed_contract_entry_is_rejected(self):
        with self.assertRaises(ValueError):
            index_contracts(["sc-1"])

    def test_contract_override_is_per_ticket(self):
        tickets = [
            dict(TICKET, ticket_id="t1", service_contract_id="sc-1"),
            dict(TICKET, ticket_id="t2"),
        ]
        rows = route_tickets(tickets, [CUSTOMER], [QUEUE_EAST], index_contracts(self.CONTRACTS))
        self.assertEqual([row["routed_by"] for row in rows], ["contract", "queue"])
        self.assertEqual([row["queue_id"] for row in rows], ["vip-desk", "east"])


class SlaBreachTests(unittest.TestCase):
    ROWS = [
        {"ticket_id": "t1", "queue_id": "q-a", "due_at": "2026-12-01T01:00:00Z"},
        {"ticket_id": "t2", "queue_id": "q-b", "due_at": "2026-12-01T05:00:00Z"},
        {"ticket_id": "t3", "queue_id": "q-a", "due_at": "2026-12-01T00:30:00Z"},
        {"ticket_id": "t4", "queue_id": "q-b", "due_at": "2026-12-01T09:00:00Z"},
    ]

    def test_groups_overdue_tickets_by_queue_in_assignment_order(self):
        self.assertEqual(sla_breaches(self.ROWS, "2026-12-01T06:00:00Z"), {
            "q-a": {"overdue_count": 2, "ticket_ids": ["t1", "t3"]},
            "q-b": {"overdue_count": 1, "ticket_ids": ["t2"]},
        })

    def test_due_exactly_at_as_of_is_not_overdue(self):
        rows = [{"ticket_id": "t1", "queue_id": "q-a", "due_at": "2026-12-01T06:00:00Z"}]
        self.assertEqual(sla_breaches(rows, "2026-12-01T06:00:00Z"), {})

    def test_empty_object_when_nothing_is_overdue(self):
        self.assertEqual(sla_breaches(self.ROWS, "2026-11-30T00:00:00Z"), {})
        self.assertEqual(sla_breaches([], "2026-12-01T06:00:00Z"), {})


class CliTests(unittest.TestCase):
    FIELDS = [
        "ticket_id", "customer_id", "service_contract_id", "category",
        "queue_id", "priority", "routed_by", "opened_at", "due_at",
    ]

    def _write_inputs(self, tmp, tickets, contracts=None):
        tmp = Path(tmp)
        (tmp / "tickets.json").write_text(json.dumps({"tickets": tickets}), encoding="utf-8")
        (tmp / "customers.json").write_text(json.dumps({"customers": [CUSTOMER]}), encoding="utf-8")
        (tmp / "queues.json").write_text(json.dumps({"queues": [QUEUE_EAST]}), encoding="utf-8")
        argv = [
            "--tickets", str(tmp / "tickets.json"),
            "--customers", str(tmp / "customers.json"),
            "--queues", str(tmp / "queues.json"),
            "--output-dir", str(tmp / "nested" / "build"),
            "--as-of", "2026-12-01T12:00:00Z",
        ]
        if contracts is not None:
            (tmp / "contracts.json").write_text(json.dumps({"contracts": contracts}), encoding="utf-8")
            argv += ["--contracts", str(tmp / "contracts.json")]
        return tmp / "nested" / "build", argv

    def test_writes_csv_with_required_columns_and_creates_output_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            output_dir, argv = self._write_inputs(tmp, [TICKET])
            self.assertEqual(main(argv), 0)
            with (output_dir / "assignments.csv").open(encoding="utf-8", newline="") as stream:
                reader = csv.DictReader(stream)
                self.assertEqual(reader.fieldnames, self.FIELDS)
                rows = list(reader)
            self.assertEqual(rows, [{
                "ticket_id": "t1",
                "customer_id": "c1",
                "service_contract_id": "",
                "category": "billing",
                "queue_id": "east",
                "priority": "1",
                "routed_by": "queue",
                "opened_at": "2026-12-01T08:00:00Z",
                "due_at": "2026-12-02T20:00:00Z",
            }])
            self.assertEqual(json.loads((output_dir / "sla_breaches.json").read_text(encoding="utf-8")), {})

    def test_removes_stale_assignments_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            output_dir, argv = self._write_inputs(tmp, [TICKET])
            output_dir.mkdir(parents=True)
            stale = output_dir / "assignments.json"
            stale.write_text("[]", encoding="utf-8")
            self.assertEqual(main(argv), 0)
            self.assertFalse(stale.exists())
            self.assertTrue((output_dir / "assignments.csv").exists())

    def test_contract_routing_end_to_end_and_breach_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            tickets = [dict(TICKET, service_contract_id="sc-1")]
            contracts = [{"service_contract_id": "sc-1", "routes": {"billing": {"queue_id": "vip", "sla_hours": 1}}}]
            output_dir, argv = self._write_inputs(tmp, tickets, contracts)
            self.assertEqual(main(argv), 0)
            with (output_dir / "assignments.csv").open(encoding="utf-8", newline="") as stream:
                row = list(csv.DictReader(stream))[0]
            self.assertEqual((row["queue_id"], row["routed_by"], row["due_at"]), ("vip", "contract", "2026-12-01T09:00:00Z"))
            self.assertEqual(json.loads((output_dir / "sla_breaches.json").read_text(encoding="utf-8")), {
                "vip": {"overdue_count": 1, "ticket_ids": ["t1"]},
            })

    def test_unknown_contract_id_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            output_dir, argv = self._write_inputs(tmp, [dict(TICKET, service_contract_id="sc-nope")], [])
            with self.assertRaises(SystemExit) as caught:
                main(argv)
            self.assertEqual(caught.exception.code, 2)
            self.assertFalse(output_dir.exists())

    def test_as_of_is_required(self):
        with self.assertRaises(SystemExit) as caught:
            main(["--tickets", "t", "--customers", "c", "--queues", "q", "--output-dir", "o"])
        self.assertEqual(caught.exception.code, 2)

    def test_csv_quotes_values_containing_commas(self):
        with tempfile.TemporaryDirectory() as tmp:
            ticket = dict(TICKET, ticket_id="t,1", category="billing")
            output_dir, argv = self._write_inputs(tmp, [ticket])
            self.assertEqual(main(argv), 0)
            with (output_dir / "assignments.csv").open(encoding="utf-8", newline="") as stream:
                reader = csv.DictReader(stream)
                self.assertEqual(next(reader)["ticket_id"], "t,1")

    def test_bad_as_of_writes_no_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            output_dir, argv = self._write_inputs(tmp, [TICKET])
            argv[-1] = "not-a-time"
            with self.assertRaises(SystemExit) as caught:
                main(argv)
            self.assertEqual(caught.exception.code, 2)
            self.assertFalse(output_dir.exists())


if __name__ == "__main__":
    unittest.main()
